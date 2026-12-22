-- Phase 6. Append-only decisions, derived snapshots and current source binding.
create table silora_private.case_reconciliations(
 workspace_id uuid not null, case_id uuid not null, version integer not null check(version>0),
 actor uuid not null references auth.users(id), request_id uuid not null,
 digest text not null, command jsonb not null, result jsonb not null,
 created_at timestamptz not null default clock_timestamp(),
 primary key(workspace_id,case_id,version), unique(workspace_id,case_id,request_id),
 foreign key(workspace_id,case_id) references public.cases(workspace_id,id),
 check(jsonb_typeof(result)='object' and octet_length(result::text)<=8000000)
);
alter table silora_private.case_reconciliations enable row level security;
revoke all on silora_private.case_reconciliations from public,anon,authenticated,service_role,silora_document_worker,silora_storage_broker;
create trigger immutable_case_review before update or delete on silora_private.case_reconciliations
 for each row execute function silora_private.preserve_extraction();

create function silora_private.case_inputs(w uuid,c uuid) returns jsonb language sql stable security definer set search_path='' as $$
 with latest as (
 select distinct on(e.document_id) e.* from public.document_extractions e join public.documents d on d.id=e.document_id
 where e.workspace_id=w and e.case_id=c and d.deleted_at is null and d.status<>'deleted'
 order by e.document_id,e.version desc
 ), sources as (
 select e.*,coalesce(k.category,'unknown') as category,coalesce(r.action='confirmed',false) as confirmed,
 h.rev,case when h.rev is null then m.report else p.report end as data
 from latest e join public.document_classifications k on k.extraction_id=e.id
 left join public.document_extraction_reviews r on r.extraction_id=e.id and r.revision=e.review_revision
 left join lateral(select max(revision) rev from public.review_history where extraction_id=e.id and action='corrected') h on true
 left join silora_private.governance_reports m on m.extraction_id=e.id
 left join silora_private.corrected_reports p on p.extraction_id=e.id and p.revision=h.rev
 ), parties as (
 select o.* from silora_private.entity_observations o join sources s on s.id=o.extraction_id
 where s.confirmed and s.rev is null and s.data->>'status'='ready'
 ), links as (
 select distinct on(a.id,b.id) a.fact_id as first,b.fact_id as second,r.decision,r.revision
 from silora_private.entity_decisions r join parties a on r.first_id=a.id join parties b on r.second_id=b.id
 where r.workspace_id=w order by a.id,b.id,r.revision desc
 )
 select jsonb_build_object('identities',coalesce((select jsonb_agg(to_jsonb(l) order by l.first,l.second) from links l),'[]'),
 'documents',coalesce((select jsonb_agg(jsonb_build_object(
 'document',s.document_id,'extraction',s.id,'version',s.version,'revision',s.review_revision,'category',s.category,
 'confirmed',s.confirmed,'ready',coalesce(s.data->>'status'='ready',false),'missing',s.missing_fields,
 'fields',coalesce((select jsonb_agg(jsonb_build_object('id',f.id,'path',f.fact_type,'row',f.row_index,'raw',f.raw_value,
 'correction',h.revision,'status',case when last_review.action='rejected' then 'rejected' else coalesce(x.status,'unavailable') end,
 'value',case when last_review.action is distinct from 'rejected' then x.value end,'transformation',x.transformation,
 'locator',f.source_locator,'method',f.extraction_method,'extractor',f.extractor_version) order by f.id)
 from public.extracted_facts f
 left join jsonb_to_recordset(s.data->'canonical') x(path text,"row" int,value text,status text,transformation text)
 on x.path=f.fact_type and x."row" is not distinct from f.row_index
 left join public.current_field_reviews h on h.fact_id=f.id
 left join lateral(select action from public.review_history where fact_id=f.id order by revision desc limit 1) last_review on true
 where s.confirmed and s.data->>'status'='ready' and f.extraction_id=s.id and f.fact_type not like '%.items.%'
 and f.fact_type not like '%.candidate' and split_part(f.fact_type,'.',2) not in ('account','ifsc','terms','gstin','parties','title')),'[]'))
 order by s.id) from sources s),'[]'))
$$;
revoke all on function silora_private.case_inputs(uuid,uuid) from public,anon,authenticated,service_role;

create function public.reconciliation_state(p_workspace uuid,p_case uuid)
returns jsonb language plpgsql security definer set search_path='' as $$
declare inputs jsonb; fingerprint text; last_version silora_private.case_reconciliations; history jsonb;
begin
 if coalesce(silora_private.my_role(p_workspace),'') not in ('owner','admin','reviewer')
 or not exists(select from public.cases where workspace_id=p_workspace and id=p_case)
 then raise insufficient_privilege;end if;
 inputs:=silora_private.case_inputs(p_workspace,p_case);
 fingerprint:=encode(sha256(convert_to(inputs::text,'UTF8')),'hex');
 select * into last_version from silora_private.case_reconciliations where workspace_id=p_workspace and case_id=p_case order by version desc limit 1;
 select jsonb_agg(jsonb_build_object('version',version,'created_at',created_at,'actor',actor,'command',command) order by version desc)
 into history from silora_private.case_reconciliations where workspace_id=p_workspace and case_id=p_case;
 insert into silora_private.governance_events(workspace_id,document_id,extraction_id,actor_id,event,outcome)
 select p_workspace,(x->>'document')::uuid,(x->>'extraction')::uuid,auth.uid(),'extraction_read','reconciliation'
 from jsonb_array_elements(inputs->'documents') x;
 return jsonb_build_object('inputs',inputs,'digest',fingerprint,'version',coalesce(last_version.version,0),
 'stale',coalesce(last_version.digest<>fingerprint,false),'history',coalesce(history,'[]'),
 'decisions',case when last_version.digest=fingerprint then last_version.result->'decisions' else '{}'::jsonb end);
end $$;
revoke all on function public.reconciliation_state(uuid,uuid) from public,anon;
grant execute on function public.reconciliation_state(uuid,uuid) to authenticated;

create function public.append_reconciliation(p_workspace uuid,p_case uuid,p_actor uuid,p_command jsonb,p_result jsonb)
returns integer language plpgsql security definer set search_path='' as $$
declare current_version int; previous silora_private.case_reconciliations; fingerprint text;
begin
 perform from public.workspace_memberships where workspace_id=p_workspace and user_id=p_actor and active and role in ('owner','admin','reviewer') for share;
 if not found then raise insufficient_privilege;end if;
 perform from public.cases where workspace_id=p_workspace and id=p_case and status not in ('archived','resolved') for update;
 if not found then raise insufficient_privilege;end if;
 select * into previous from silora_private.case_reconciliations where workspace_id=p_workspace and case_id=p_case and request_id=(p_command->>'request_id')::uuid;
 if found then
 if previous.actor=p_actor and previous.command=p_command then return previous.version;end if;
 raise sqlstate 'PT409' using message='Request changed';end if;
 perform from public.documents where workspace_id=p_workspace and case_id=p_case order by id for update;
 select coalesce(max(version),0) into current_version from silora_private.case_reconciliations where workspace_id=p_workspace and case_id=p_case;
 fingerprint:=encode(sha256(convert_to(silora_private.case_inputs(p_workspace,p_case)::text,'UTF8')),'hex');
 if current_version is distinct from (p_command->>'version')::int or fingerprint is distinct from p_command->>'digest'
 then raise sqlstate 'PT409' using message='Reload evidence';end if;
 insert into silora_private.case_reconciliations(workspace_id,case_id,version,actor,request_id,digest,command,result)
 values(p_workspace,p_case,current_version+1,p_actor,(p_command->>'request_id')::uuid,fingerprint,p_command,p_result);
 return current_version+1;
end $$;
revoke all on function public.append_reconciliation(uuid,uuid,uuid,jsonb,jsonb) from public,anon,authenticated;
grant execute on function public.append_reconciliation(uuid,uuid,uuid,jsonb,jsonb) to service_role;
