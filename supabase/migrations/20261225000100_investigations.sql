-- One private, immutable event stream per reviewer and investigation.
create table silora_private.investigation_turns(
 workspace uuid not null, case_id uuid not null, actor uuid not null references auth.users,
 session_id uuid not null, sequence int not null check(sequence between 0 and 99),
 version int not null, digest text not null, run_id uuid references silora_private.analysis_runs,
 review_count int not null, request jsonb not null, answer jsonb not null,
 at timestamptz not null default clock_timestamp(),
 primary key(workspace,case_id,actor,session_id,sequence),
 foreign key(workspace,case_id,version) references silora_private.case_reconciliations(workspace_id,case_id,version),
 check(octet_length(request::text)<16000 and octet_length(answer::text)<150000)
);
alter table silora_private.investigation_turns enable row level security;
revoke all on silora_private.investigation_turns from public,anon,authenticated,service_role,silora_document_worker,silora_storage_broker;
create trigger preserve_investigation before update or delete on silora_private.investigation_turns for each row execute function silora_private.preserve_extraction();

create function public.investigation_history(p_workspace uuid,p_case uuid,p_session uuid default null)
returns jsonb language plpgsql security definer set search_path='' as $$
declare state jsonb;
begin
 if coalesce(silora_private.my_role(p_workspace),'') not in ('owner','admin','reviewer') then raise insufficient_privilege; end if;
 state:=public.reconciliation_state(p_workspace,p_case);
 if p_session is null then
 return (select coalesce(jsonb_agg(item order by last_at desc),'[]') from (
 select jsonb_build_object('session',session_id,'objective',request->>'objective','at',at,'status',answer->>'status') item,at last_at from (
 select distinct on(session_id) session_id,request,answer,at from silora_private.investigation_turns
 where workspace=p_workspace and case_id=p_case and actor=auth.uid()
 order by session_id,sequence desc) s order by at desc limit 100) recent);
 end if;
 return (select coalesce(jsonb_agg(jsonb_build_object('request',t.request,'answer',t.answer,'at',t.at,'version',t.version,'digest',t.digest,'review_count',t.review_count,
 'stale', t.version is distinct from (state->>'version')::int or t.digest is distinct from state->>'digest' or coalesce((state->>'stale')::boolean,true)
 or t.review_count<>(select count(*) from silora_private.finding_reviews v where v.run_id=t.run_id)) order by t.sequence),'[]')
 from silora_private.investigation_turns t where workspace=p_workspace and case_id=p_case and actor=auth.uid() and session_id=p_session);
end $$;
revoke all on function public.investigation_history(uuid,uuid,uuid) from public,anon;
grant execute on function public.investigation_history(uuid,uuid,uuid) to authenticated;

create function public.append_investigation(p_workspace uuid,p_case uuid,p_actor uuid,p_version int,p_digest text,p_reviews int,p_request jsonb,p_answer jsonb)
returns int language plpgsql security definer set search_path='' as $$
declare sid uuid:=(p_request->>'session')::uuid; rid uuid:=(p_request->>'run')::uuid; prior silora_private.investigation_turns; n int;
begin
 perform from public.workspace_memberships where workspace_id=p_workspace and user_id=p_actor and active and role in ('owner','admin','reviewer') for share;
 if not found then raise insufficient_privilege; end if;
 perform from public.cases where workspace_id=p_workspace and id=p_case and status not in ('archived','resolved') for update;
 if not found then raise insufficient_privilege; end if;
 perform from public.documents where workspace_id=p_workspace and case_id=p_case order by id for update;
 select * into prior from silora_private.investigation_turns where workspace=p_workspace and case_id=p_case and actor=p_actor and session_id=sid order by sequence desc limit 1;
 n:=coalesce(prior.sequence+1,0);
 if n is distinct from (p_request->>'expected')::int or prior.answer->>'status'='closed'
 or (n>0 and prior.request->>'objective' is distinct from p_request->>'objective')
 or p_version is distinct from (select max(version) from silora_private.case_reconciliations where workspace_id=p_workspace and case_id=p_case)
 or p_digest is distinct from (select digest from silora_private.case_reconciliations where workspace_id=p_workspace and case_id=p_case and version=p_version)
 or p_digest is distinct from encode(sha256(convert_to(silora_private.case_inputs(p_workspace,p_case)::text,'UTF8')),'hex')
 or (rid is not null and not exists(select from silora_private.analysis_runs where id=rid and workspace=p_workspace and case_id=p_case and reconciliation=p_version and digest=p_digest))
 or p_reviews is distinct from (select count(*)::int from silora_private.finding_reviews where run_id=rid)
 then raise sqlstate 'PT409' using message='Refresh investigation'; end if;
 insert into silora_private.investigation_turns(workspace,case_id,actor,session_id,sequence,version,digest,run_id,review_count,request,answer)
 values(p_workspace,p_case,p_actor,sid,n,p_version,p_digest,rid,p_reviews,p_request,p_answer);
 return n+1;
end $$;
revoke all on function public.append_investigation(uuid,uuid,uuid,int,text,int,jsonb,jsonb) from public,anon,authenticated;
grant execute on function public.append_investigation(uuid,uuid,uuid,int,text,int,jsonb,jsonb) to service_role;
