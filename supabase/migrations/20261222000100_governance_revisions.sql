-- Correction projections are immutable. Only ephemeral leases can be replaced.
create table silora_private.corrected_reports(
 extraction_id uuid not null,revision integer not null,report jsonb not null,
 created_at timestamptz not null default clock_timestamp(),
 primary key(extraction_id,revision),
 foreign key(extraction_id,revision) references public.review_history(extraction_id,revision),
 check(octet_length(report::text)<=8000000 and report->>'status' in ('ready','failed'))
);
create trigger immutable_projection before update or delete on silora_private.corrected_reports
 for each row execute function silora_private.preserve_extraction();
create table silora_private.projection_leases(
 extraction_id uuid primary key references public.document_extractions(id),
 revision integer not null, token uuid not null, expires timestamptz not null
);
alter table silora_private.corrected_reports enable row level security;
alter table silora_private.projection_leases enable row level security;
revoke all on silora_private.corrected_reports,silora_private.projection_leases from public,anon,authenticated,silora_document_worker,silora_storage_broker;
alter table silora_private.governance_events
 add column correlation_id uuid not null default gen_random_uuid(),
 add column outcome text not null default 'authorized',
 add column purpose_id uuid;
create index correction_lookup on public.review_history(extraction_id,revision desc) where action='corrected';

create function silora_private.take_projection() returns jsonb language plpgsql security definer set search_path='' as $$
declare src record; ticket uuid:=gen_random_uuid(); payload jsonb;
begin
 select e.*,h.revision,h.reviewer_id into src from public.document_extractions e
 join public.documents d on d.id=e.document_id
 join lateral (select revision,reviewer_id from public.review_history where extraction_id=e.id and action='corrected' order by revision desc limit 1) h on true
 where d.deleted_at is null and d.status<>'deleted'
 and not exists(select from public.document_extractions n where n.document_id=e.document_id and n.version>e.version)
 and not exists(select from silora_private.corrected_reports r where r.extraction_id=e.id and r.revision=h.revision)
 and not exists(select from silora_private.projection_leases l where l.extraction_id=e.id and l.revision=h.revision and l.expires>now())
 order by e.id limit 1 for update of e skip locked;
 if not found then return null; end if;
 insert into silora_private.projection_leases values(src.id,src.revision,ticket,now()+interval '5 minutes')
 on conflict(extraction_id) do update set revision=excluded.revision,token=excluded.token,expires=excluded.expires;
 insert into silora_private.governance_events(workspace_id,document_id,extraction_id,actor_id,event,correlation_id,outcome)
 values(src.workspace_id,src.document_id,src.id,src.reviewer_id,'extraction_read',ticket,'worker_input');
 select jsonb_agg(jsonb_build_object('fact',f.id,'path',f.fact_type,'row',f.row_index,
 'value',coalesce(h.new_value,f.raw_value),'revision',h.revision,
 'conflict',h.revision is null and exists(select from jsonb_array_elements(src.validation_errors) x where x->>'code'='conflict' and x->>'field_path'=f.fact_type))
 order by f.id) into payload from public.extracted_facts f
 left join lateral(select revision,new_value from public.review_history where fact_id=f.id and action='corrected' and revision<=src.revision order by revision desc limit 1) h on true
 where f.extraction_id=src.id;
 return jsonb_build_object('token',ticket,'version',src.version,'revision',src.revision,'extraction',src.id,'fields',payload);
end $$;
create function silora_private.finish_projection(ticket uuid,data jsonb) returns boolean language plpgsql security definer set search_path='' as $$
declare src record;
begin
 select e.*,l.revision,h.reviewer_id into src from silora_private.projection_leases l
 join public.document_extractions e on e.id=l.extraction_id join public.documents d on d.id=e.document_id
 join public.review_history h on h.extraction_id=e.id and h.revision=l.revision
 where l.token=ticket and l.expires>now() and d.deleted_at is null and d.status<>'deleted' for update of d,e,l;
 if not found or exists(select from public.review_history where extraction_id=src.id and action='corrected' and revision>src.revision)
 or exists(select from public.document_extractions where document_id=src.document_id and version>src.version) then return false;end if;
 if octet_length(data::text)>8000000 then data:='{"status":"failed"}';end if;
 insert into silora_private.corrected_reports values(src.id,src.revision,data);
 delete from silora_private.projection_leases where token=ticket;
 insert into silora_private.governance_events(workspace_id,document_id,extraction_id,actor_id,event,correlation_id,outcome)
 values(src.workspace_id,src.document_id,src.id,src.reviewer_id,case when data->>'status'='ready' then 'processed' else 'failed' end,ticket,data->>'status');
 return true;
end $$;
revoke all on function silora_private.take_projection(),silora_private.finish_projection(uuid,jsonb) from public,anon,authenticated;
grant execute on function silora_private.take_projection(),silora_private.finish_projection(uuid,jsonb) to silora_document_worker;

alter function public.read_governance(uuid,uuid,uuid,boolean) rename to read_machine_governance;
revoke all on function public.read_machine_governance(uuid,uuid,uuid,boolean) from public,anon,authenticated;
create function public.read_governance(p_workspace uuid,p_document uuid,p_extraction uuid,p_restricted boolean)
returns jsonb language plpgsql security definer set search_path='' as $$
declare base jsonb; rev int; projection jsonb;
begin
 base:=public.read_machine_governance(p_workspace,p_document,p_extraction,p_restricted);
 if p_restricted is not true then return base;end if;
 select max(revision) into rev from public.review_history where extraction_id=p_extraction and action='corrected';
 if rev is null then return base;end if;
 select report into projection from silora_private.corrected_reports where extraction_id=p_extraction and revision=rev;
 if projection->>'status'='ready' then
 return jsonb_build_object('status','ready','corrected',true,'projection','ready','revision',rev,
 'canonical',projection->'canonical','entities',projection->'entities','duplicates',projection->'duplicates','protected_fields',projection->'protected_fields');
 end if;
 return base||jsonb_build_object('corrected',true,'revision',rev,'projection',coalesce(projection->>'status','pending'),'pairs','[]'::jsonb);
end $$;
revoke all on function public.read_governance(uuid,uuid,uuid,boolean) from public,anon;
grant execute on function public.read_governance(uuid,uuid,uuid,boolean) to authenticated;

create function silora_private.guard_identity() returns trigger language plpgsql set search_path='' as $$
begin
 if new.decision='same' and exists(select from silora_private.entity_observations x join silora_private.entity_observations y on x.workspace_id=y.workspace_id
 where x.id=new.first_id and y.id=new.second_id and x.identifier<>y.identifier)
 then raise sqlstate 'PT409' using message='Conflicting identifiers';end if;
 return new;
end $$;
create trigger guard_identity before insert on silora_private.entity_decisions for each row execute function silora_private.guard_identity();

-- Operator-only inventory for deletion planning. No expiry or purge policy implied.
create view silora_private.retention_inventory with (security_invoker=true) as
 select d.workspace_id,d.id as document_id,d.deleted_at,
 (select count(*) from public.extracted_facts where document_id=d.id) facts,
 (select count(*) from public.review_history where document_id=d.id) reviews,
 (select count(*) from silora_private.governance_reports where document_id=d.id) previews,
 (select count(*) from silora_private.corrected_reports r join public.document_extractions e on e.id=r.extraction_id where e.document_id=d.id) projections,
 (select count(*) from silora_private.governance_events where document_id=d.id) audit_events,
 (select count(*) from silora_private.entity_observations where document_id=d.id) observations
 from public.documents d;
revoke all on silora_private.retention_inventory from public,anon,authenticated,silora_document_worker,silora_storage_broker;
