-- Phase 5 depends on all three local Phase 4 migrations. No login credentials.
create table silora_private.governance_events(
 id bigint generated always as identity primary key,
 workspace_id uuid not null, document_id uuid not null, extraction_id uuid,
 actor_id uuid not null, event text not null check(event in
 ('original_read','extraction_read','governance_read','processed','failed','resolution')),
 occurred_at timestamptz not null default clock_timestamp(),
 foreign key(workspace_id,document_id) references public.documents(workspace_id,id),
 foreign key(workspace_id,document_id,extraction_id) references public.document_extractions(workspace_id,document_id,id)
);
alter table silora_private.governance_events enable row level security;
revoke all on silora_private.governance_events from public,anon,authenticated,silora_document_worker,silora_storage_broker;
create index governance_audit_scope on silora_private.governance_events(workspace_id,document_id,occurred_at desc);
create trigger immutable_governance_events before update or delete on silora_private.governance_events
 for each row execute function silora_private.preserve_extraction();

create function public.audit_evidence_access(p_workspace uuid,p_document uuid,p_extraction uuid)
returns boolean language plpgsql security definer set search_path='' as $$
begin
 if not coalesce(public.is_workspace_member(p_workspace),false) or not exists(
 select from public.documents where workspace_id=p_workspace and id=p_document and deleted_at is null and status<>'deleted')
 or (p_extraction is not null and not exists(select from public.document_extractions where
 workspace_id=p_workspace and document_id=p_document and id=p_extraction)) then raise insufficient_privilege; end if;
 insert into silora_private.governance_events(workspace_id,document_id,extraction_id,actor_id,event)
 values(p_workspace,p_document,p_extraction,auth.uid(),case when p_extraction is null then 'original_read' else 'extraction_read' end);
 return true;
end $$;
revoke all on function public.audit_evidence_access(uuid,uuid,uuid) from public,anon,authenticated;
grant execute on function public.audit_evidence_access(uuid,uuid,uuid) to authenticated;

create table silora_private.governance_reports(
 extraction_id uuid primary key, workspace_id uuid not null, document_id uuid not null,
 report jsonb not null check(jsonb_typeof(report)='object' and octet_length(report::text)<=8000000),
 created_at timestamptz not null default now(),
 foreign key(workspace_id,document_id,extraction_id) references public.document_extractions(workspace_id,document_id,id)
);
create table silora_private.entity_observations(
 id uuid primary key default gen_random_uuid(), workspace_id uuid not null, document_id uuid not null,
 extraction_id uuid not null references silora_private.governance_reports(extraction_id),
 fact_id uuid not null, kind text not null, display text not null, alias text not null, identifier text,
 unique(workspace_id,id),unique(extraction_id,fact_id),
 foreign key(workspace_id,document_id,extraction_id) references public.document_extractions(workspace_id,document_id,id),
 foreign key(workspace_id,extraction_id,fact_id) references public.extracted_facts(workspace_id,extraction_id,id)
);
create index entity_alias on silora_private.entity_observations(workspace_id,alias);
create index entity_identifier on silora_private.entity_observations(workspace_id,identifier) where identifier is not null;
create table silora_private.entity_decisions(
 workspace_id uuid not null, first_id uuid not null, second_id uuid not null, revision integer not null check(revision>0),
 decision text not null check(decision in ('same','distinct','defer')), reviewer_id uuid not null,
 created_at timestamptz not null default clock_timestamp(),check(first_id<second_id),
 primary key(workspace_id,first_id,second_id,revision),
 foreign key(workspace_id,first_id) references silora_private.entity_observations(workspace_id,id),
 foreign key(workspace_id,second_id) references silora_private.entity_observations(workspace_id,id)
);
do $$declare t text;begin
 foreach t in array array['governance_reports','entity_observations','entity_decisions'] loop
 execute format('alter table silora_private.%I enable row level security',t);
 execute format('revoke all on silora_private.%I from public,anon,authenticated,silora_document_worker,silora_storage_broker',t);
 execute format('create trigger immutable_derived before update or delete on silora_private.%I for each row execute function silora_private.preserve_extraction()',t);
 end loop;
end $$;

create function public.resolve_entity_pair(p_workspace uuid,p_document uuid,p_extraction uuid,p_left uuid,p_right uuid,p_expected integer,p_decision text)
returns integer language plpgsql security definer set search_path='' as $$
declare current_revision int; a uuid:=least(p_left,p_right); b uuid:=greatest(p_left,p_right);
begin
 if coalesce(silora_private.my_role(p_workspace),'') not in ('owner','admin','reviewer') then raise insufficient_privilege; end if;
 perform d.id from public.documents d join public.cases c on c.workspace_id=d.workspace_id and c.id=d.case_id
 where d.workspace_id=p_workspace and d.id in (select document_id from silora_private.entity_observations where workspace_id=p_workspace and id in (a,b))
 and d.deleted_at is null and d.status<>'deleted' and c.status not in ('resolved','archived') order by d.id for update of d for share of c;
 if not exists(select from silora_private.entity_observations x join silora_private.entity_observations y on y.workspace_id=x.workspace_id
 where x.workspace_id=p_workspace and x.id=p_left and y.id=p_right and x.id<>y.id and x.document_id=p_document and x.extraction_id=p_extraction
 and (x.alias=y.alias or x.identifier=y.identifier)
 and not exists(select from public.documents d join public.cases c on c.id=d.case_id where d.id in (x.document_id,y.document_id)
 and (d.deleted_at is not null or d.status='deleted' or c.status in ('resolved','archived'))))
 then raise insufficient_privilege;end if;
 if exists(select from silora_private.entity_observations o join public.document_extractions e on e.id=o.extraction_id
 where o.id in (a,b) and (exists(select from public.document_extractions n where n.document_id=o.document_id and n.version>e.version)
 or exists(select from public.review_history h where h.extraction_id=e.id and h.action='corrected')))
 then raise sqlstate 'PT409' using message='Source changed';end if;
 select coalesce(max(revision),0) into current_revision from silora_private.entity_decisions where workspace_id=p_workspace and first_id=a and second_id=b;
 if current_revision is distinct from p_expected then raise sqlstate 'PT409' using message='Reload decisions'; end if;
 insert into silora_private.entity_decisions(workspace_id,first_id,second_id,revision,decision,reviewer_id)
 values(p_workspace,a,b,current_revision+1,p_decision,auth.uid());
 insert into silora_private.governance_events(workspace_id,document_id,extraction_id,actor_id,event)
 values(p_workspace,p_document,p_extraction,auth.uid(),'resolution');
 return current_revision+1;
end $$;
revoke all on function public.resolve_entity_pair(uuid,uuid,uuid,uuid,uuid,integer,text) from public,anon,authenticated;
grant execute on function public.resolve_entity_pair(uuid,uuid,uuid,uuid,uuid,integer,text) to authenticated;

create function silora_private.entity_pairs(p_workspace uuid,p_extraction uuid) returns jsonb
 language sql stable set search_path='' as $$
 select coalesce(jsonb_agg(to_jsonb(pair)),'[]'::jsonb) from (
 select x.id as left_id,y.id as right_id,x.display as source,y.display as candidate,
 x.fact_id as source_fact,y.fact_id as candidate_fact,y.document_id,y.extraction_id,
 case when x.identifier=y.identifier then 'identifier'
 when x.identifier<>y.identifier then 'conflict' else 'alias' end as reason,
 coalesce(r.revision,0) as revision,r.decision,r.reviewer_id,r.created_at
 from silora_private.entity_observations x join silora_private.entity_observations y on
 x.workspace_id=y.workspace_id and x.id<>y.id and (x.alias=y.alias or x.identifier=y.identifier)
 join public.documents d on d.id=y.document_id and d.workspace_id=p_workspace and d.deleted_at is null and d.status<>'deleted'
 join public.document_extractions e on e.id=y.extraction_id
 left join lateral (select revision,decision,reviewer_id,created_at from silora_private.entity_decisions
 where workspace_id=p_workspace and first_id=least(x.id,y.id) and second_id=greatest(x.id,y.id)
 order by revision desc limit 1) r on true
 where x.workspace_id=p_workspace and x.extraction_id=p_extraction
 and (x.document_id<>y.document_id or (x.extraction_id=y.extraction_id and x.id<y.id))
 and not exists(select from public.document_extractions n where n.document_id=e.document_id and n.version>e.version)
 order by x.id,y.id limit 101) pair
$$;
revoke all on function silora_private.entity_pairs(uuid,uuid) from public,anon,authenticated;

-- Publication and its derivative share a transaction. A failed derivative has no preview.
create function silora_private.publish_governed_job(p_job uuid,p_owner uuid,p_attempt int,p_status text,p_schema int,
 p_classification jsonb,p_fields jsonb,p_missing text[],p_errors jsonb,p_methods text[],p_method text,p_report jsonb)
returns uuid language plpgsql security definer set search_path='' as $$
declare v uuid; e public.document_extractions; state text:='processed';
begin
 v:=silora_private.finish_processing_job(p_job,p_owner,p_attempt,p_status,p_schema,p_classification,p_fields,p_missing,p_errors,p_methods,p_method);
 select * into strict e from public.document_extractions where id=v;
 begin
  if p_report->>'status' is distinct from 'ready' then raise check_violation;end if;
  insert into silora_private.governance_reports(extraction_id,workspace_id,document_id,report) values(v,e.workspace_id,e.document_id,p_report);
  insert into silora_private.entity_observations(workspace_id,document_id,extraction_id,fact_id,kind,display,alias,identifier)
   select e.workspace_id,e.document_id,v,f.id,x.kind,x.display,x.alias,x.identifier
   from jsonb_to_recordset(p_report->'entities') as x(path text,"row" int,kind text,display text,alias text,identifier text)
   join public.extracted_facts f on f.extraction_id=v and f.fact_type=x.path and f.row_index is not distinct from x."row";
  if (select count(*) from silora_private.entity_observations where extraction_id=v)<>jsonb_array_length(p_report->'entities') then raise check_violation;end if;
 exception when integrity_constraint_violation or data_exception then
  state:='failed';
  insert into silora_private.governance_reports(extraction_id,workspace_id,document_id,report)
   values(v,e.workspace_id,e.document_id,'{"status":"failed"}');
 end;
 insert into silora_private.governance_events(workspace_id,document_id,extraction_id,actor_id,event)
 select e.workspace_id,e.document_id,v,requested_by,state from public.document_processing_jobs where id=p_job;
 return v;
end $$;
revoke all on function silora_private.publish_governed_job(uuid,uuid,int,text,int,jsonb,jsonb,text[],jsonb,text[],text,jsonb) from public,anon,authenticated;
grant execute on function silora_private.publish_governed_job(uuid,uuid,int,text,int,jsonb,jsonb,text[],jsonb,text[],text,jsonb) to silora_document_worker;

create function public.read_governance(p_workspace uuid,p_document uuid,p_extraction uuid,p_restricted boolean)
returns jsonb language plpgsql security definer set search_path='' as $$
declare data jsonb; pairs jsonb;
begin
 if coalesce(silora_private.my_role(p_workspace),'') not in ('owner','admin','reviewer') then raise insufficient_privilege;end if;
 if not exists(select from public.document_extractions e join public.documents d on e.document_id=d.id and e.workspace_id=d.workspace_id
 where e.workspace_id=p_workspace and e.document_id=p_document and e.id=p_extraction and d.deleted_at is null and d.status<>'deleted')
 then raise insufficient_privilege;end if;
 insert into silora_private.governance_events(workspace_id,document_id,extraction_id,actor_id,event)
 values(p_workspace,p_document,p_extraction,auth.uid(),'governance_read');
 select report into data from silora_private.governance_reports where extraction_id=p_extraction and document_id=p_document and workspace_id=p_workspace;
 if data is null then return '{"status":"legacy"}'; end if;
 if data->>'status' is distinct from 'ready' then return '{"status":"failed"}'; end if;
 if p_restricted then
  pairs:=silora_private.entity_pairs(p_workspace,p_extraction);
  return jsonb_build_object('status','ready','canonical',data->'canonical','entities',data->'entities','duplicates',data->'duplicates','pairs',pairs,
    'corrected',exists(select from public.review_history where extraction_id=p_extraction and action='corrected'));
 end if;
 return jsonb_build_object('status','ready','mode',data->'mode','pages',data->'pages','policy',data->'policy');
end $$;
revoke all on function public.read_governance(uuid,uuid,uuid,boolean) from public,anon,authenticated;
grant execute on function public.read_governance(uuid,uuid,uuid,boolean) to authenticated;
