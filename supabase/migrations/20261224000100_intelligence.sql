-- Only current reconciliations can originate or review analyses.
create table silora_private.analysis_runs(
 id uuid primary key default gen_random_uuid(),workspace uuid not null,case_id uuid not null,
 actor uuid not null references auth.users(id),created timestamptz not null default clock_timestamp(),
 reconciliation int not null,digest text not null,window_config jsonb not null,analysis jsonb not null,
 foreign key(workspace,case_id,reconciliation) references silora_private.case_reconciliations(workspace_id,case_id,version),
 unique(workspace,case_id,reconciliation,digest,window_config),
 check(octet_length(analysis::text)<=6000000)
);
create table silora_private.finding_reviews(
 run_id uuid not null references silora_private.analysis_runs(id),finding text not null,
 expected int not null check(expected>=0),action text not null check(action in ('observed','dismissed','deferred')),
 note text not null check(length(note)<=800),actor uuid not null references auth.users(id),at timestamptz not null default clock_timestamp(),
 primary key(run_id,finding,expected)
);
alter table silora_private.analysis_runs enable row level security;
alter table silora_private.finding_reviews enable row level security;
revoke all on silora_private.analysis_runs,silora_private.finding_reviews from public,anon,authenticated,service_role,silora_document_worker,silora_storage_broker;
create trigger preserve_run before update or delete on silora_private.analysis_runs for each row execute function silora_private.preserve_extraction();
create trigger preserve_finding before update or delete on silora_private.finding_reviews for each row execute function silora_private.preserve_extraction();

-- Return only a case-local representative fact ID for a verified identifier.
create function silora_private.analysis_bindings(w uuid,c uuid) returns jsonb language sql stable security definer set search_path='' as $$
with sources as (
 select e.id,k.category,case when h.rev is null then m.report else p.report end as report
 from public.document_extractions e join public.documents d on d.id=e.document_id
 join public.document_classifications k on k.extraction_id=e.id
 join public.document_extraction_reviews r on r.extraction_id=e.id and r.revision=e.review_revision and r.action='confirmed'
 left join lateral(select max(revision) rev from public.review_history where extraction_id=e.id and action='corrected') h on true
 left join silora_private.governance_reports m on m.extraction_id=e.id
 left join silora_private.corrected_reports p on p.extraction_id=e.id and p.revision=h.rev
 where e.workspace_id=w and e.case_id=c and d.deleted_at is null and d.status<>'deleted'
 and not exists(select from public.document_extractions n where n.document_id=e.document_id and n.version>e.version)
), valid as (
 select s.id,f.id fact,f.fact_type,x.value from sources s join public.extracted_facts f on f.extraction_id=s.id
 join lateral jsonb_to_recordset(s.report->'canonical') x(path text,status text,value text) on x.path=f.fact_type
 where s.report->>'status'='ready' and x.status='valid' and f.row_index is null
 and f.fact_type in ('invoice.seller_account','invoice.seller_ifsc','bank_statement.account','bank_statement.ifsc')
 and (select action from public.review_history where fact_id=f.id order by revision desc limit 1) is distinct from 'rejected'
), pairs as (
 select a.id,a.fact,b.fact branch,first_value(a.fact) over(partition by a.value,b.value order by a.fact) as account
 from valid a join valid b on a.id=b.id where a.fact_type like '%account' and b.fact_type like '%ifsc'
 and a.value ~ '^[0-9]{6,24}$' and b.value ~ '^[A-Z]{4}0[A-Z0-9]{6}$'
), ids as (
 select s.id,f.id fact,first_value(f.id) over(partition by o.identifier order by f.id) identifier
 from sources s join silora_private.entity_observations o on o.extraction_id=s.id
 join public.extracted_facts f on f.extraction_id=s.id and f.fact_type='invoice.gstin'
 where o.kind='supplier' and o.identifier is not null
 and not exists(select from public.review_history where extraction_id=s.id and action in ('corrected','rejected'))
)
select coalesce(jsonb_agg(jsonb_build_object('extraction',coalesce(p.id,i.id),'account',p.account,'identifier',i.identifier,
 'facts',array_remove(array[p.fact,p.branch,i.fact],null)) order by coalesce(p.id,i.id)),'[]') from pairs p full join ids i on i.id=p.id
$$;
revoke all on function silora_private.analysis_bindings(uuid,uuid) from public,anon,authenticated;

create function public.intelligence_state(p_workspace uuid,p_case uuid,p_run uuid default null,p_review jsonb default null)
returns jsonb language plpgsql security definer set search_path='' as $$
declare state jsonb; runs jsonb; selected jsonb; target silora_private.analysis_runs; n int;
begin
 if coalesce(silora_private.my_role(p_workspace),'') not in ('owner','admin','reviewer') then raise insufficient_privilege; end if;
 if p_review is not null then
 perform from public.cases where id=p_case and workspace_id=p_workspace and status not in ('archived','resolved') for update;
 if not found then raise insufficient_privilege;end if;
 perform from public.documents where case_id=p_case and workspace_id=p_workspace order by id for update;
 end if;
 state:=public.reconciliation_state(p_workspace,p_case);
 select coalesce(jsonb_agg(jsonb_build_object('id',r.id,'workspace',r.workspace,'case_id',r.case_id,'actor',r.actor,'created',r.created,
 'reconciliation',r.reconciliation,'digest',r.digest,'window',r.window_config,
 'stale',r.reconciliation<>(state->>'version')::int or r.digest<>state->>'digest' or (state->>'stale')::boolean) order by r.created desc),'[]')
 into runs from silora_private.analysis_runs r where workspace=p_workspace and case_id=p_case;
 if p_run is null and p_review is null then
 return state||jsonb_build_object('runs',runs,'bindings',silora_private.analysis_bindings(p_workspace,p_case));end if;
 select * into target from silora_private.analysis_runs where id=p_run and workspace=p_workspace and case_id=p_case;
 if not found then raise insufficient_privilege;end if;
 select item into selected from jsonb_array_elements(runs) item where item->>'id'=p_run::text;
 if (selected->>'stale')::boolean then raise sqlstate 'PT409' using message='Stale analysis';end if;
 if p_review is not null then
 if not exists(select from jsonb_array_elements(target.analysis->'findings') f where f->>'id'=p_review->>'finding' and f->>'category'<>'coverage') then raise insufficient_privilege;end if;
 select count(*) into n from silora_private.finding_reviews where run_id=p_run and finding=p_review->>'finding';
 if n is distinct from (p_review->>'expected')::int then raise sqlstate 'PT409' using message='Stale decision';end if;
 insert into silora_private.finding_reviews(run_id,finding,expected,action,note,actor)
 values(p_run,p_review->>'finding',n,p_review->>'action',p_review->>'note',auth.uid());
 end if;
 return selected||jsonb_build_object('analysis',target.analysis,'decisions',
 (select coalesce(jsonb_agg(to_jsonb(v)-'run_id' order by v.at,v.expected),'[]') from silora_private.finding_reviews v where run_id=p_run));
end $$;
revoke all on function public.intelligence_state(uuid,uuid,uuid,jsonb) from public,anon;
grant execute on function public.intelligence_state(uuid,uuid,uuid,jsonb) to authenticated;

create function public.save_intelligence(p_workspace uuid,p_case uuid,p_actor uuid,p_version int,p_digest text,p_analysis jsonb)
returns uuid language plpgsql security definer set search_path='' as $$
declare run uuid;
begin
 perform from public.workspace_memberships where workspace_id=p_workspace and user_id=p_actor and active and role in ('owner','admin','reviewer') for share;
 if not found then raise insufficient_privilege;end if;
 perform from public.cases where id=p_case and workspace_id=p_workspace and status not in ('archived','resolved') for update;
 if not found then raise insufficient_privilege;end if;
 perform from public.documents where case_id=p_case and workspace_id=p_workspace order by id for update;
 if p_version is distinct from (select max(version) from silora_private.case_reconciliations where workspace_id=p_workspace and case_id=p_case)
 or p_digest is distinct from (select digest from silora_private.case_reconciliations where workspace_id=p_workspace and case_id=p_case and version=p_version)
 or p_digest is distinct from encode(sha256(convert_to(silora_private.case_inputs(p_workspace,p_case)::text,'UTF8')),'hex')
 then raise sqlstate 'PT409' using message='Evidence changed';end if;
 insert into silora_private.analysis_runs(workspace,case_id,actor,reconciliation,digest,window_config,analysis)
 values(p_workspace,p_case,p_actor,p_version,p_digest,p_analysis->'window',p_analysis) on conflict do nothing;
 select id into run from silora_private.analysis_runs where workspace=p_workspace and case_id=p_case and reconciliation=p_version and digest=p_digest and window_config=p_analysis->'window';
 return run;
end $$;
revoke all on function public.save_intelligence(uuid,uuid,uuid,int,text,jsonb) from public,anon,authenticated;
grant execute on function public.save_intelligence(uuid,uuid,uuid,int,text,jsonb) to service_role;
