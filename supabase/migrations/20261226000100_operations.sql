-- Restricted diagnostics. No caller-supplied email, raw exception strings or request bodies.
create table silora_private.application_errors(
 reference_id uuid primary key,
 occurred_at timestamptz not null default clock_timestamp(),
 recorded_at timestamptz not null default clock_timestamp(),
 user_id uuid, user_email text, workspace_id uuid, case_id uuid, job_id uuid,
 source text not null check(source in ('api','worker','provider','web')),
 operation text not null check(operation ~ '^[A-Za-z_][A-Za-z0-9_]{0,95}$'),
 function_name text not null check(function_name ~ '^[A-Za-z_][A-Za-z0-9_]{0,95}$'),
 module_name text not null check(module_name ~ '^[A-Za-z0-9_.]{1,160}$'),
 line_number integer check(line_number>=0),
 error_type text not null check(error_type ~ '^[A-Za-z_][A-Za-z0-9_]{0,95}$'),
 error_code text not null check(error_code ~ '^[a-z_]{1,64}$'),
 error_statement text not null check(length(error_statement)<=240),
 http_status integer check(http_status between 400 and 599),
 duration_ms integer check(duration_ms>=0)
);
alter table silora_private.application_errors enable row level security;
revoke all on silora_private.application_errors from public,anon,authenticated,service_role,silora_document_worker,silora_storage_broker;
create index application_error_recent on silora_private.application_errors(occurred_at desc);
create index application_error_actor on silora_private.application_errors(user_id,occurred_at desc) where user_id is not null;
create function public.record_application_error(p_event jsonb)
returns void language plpgsql security definer set search_path='' as $$
declare actor uuid:=(p_event->>'user_id')::uuid;
begin
 insert into silora_private.application_errors(reference_id,occurred_at,user_id,user_email,workspace_id,case_id,source,operation,function_name,module_name,line_number,error_type,error_code,error_statement,http_status,duration_ms)
 values((p_event->>'reference_id')::uuid,(p_event->>'occurred_at')::timestamptz,actor,
 (select email from auth.users where id=actor and email_confirmed_at is not null),
 (p_event->>'workspace_id')::uuid,(p_event->>'case_id')::uuid,p_event->>'source',p_event->>'operation',p_event->>'function_name',p_event->>'module_name',
 (p_event->>'line_number')::integer,p_event->>'error_type',p_event->>'error_code',p_event->>'error_statement',(p_event->>'http_status')::integer,(p_event->>'duration_ms')::integer)
 on conflict(reference_id) do nothing;
end $$;
revoke all on function public.record_application_error(jsonb) from public,anon,authenticated;
grant execute on function public.record_application_error(jsonb) to service_role;

create function silora_private.capture_worker_failure() returns trigger language plpgsql security definer set search_path='' as $$
begin
 insert into silora_private.application_errors(reference_id,occurred_at,user_id,user_email,workspace_id,case_id,job_id,source,operation,function_name,module_name,error_type,error_code,error_statement,duration_ms)
 select new.id,new.finished_at,j.requested_by,case when u.email_confirmed_at is not null then u.email end,j.workspace_id,j.case_id,j.id,
 'worker','process_document','run_once','app.workers.document_processing_worker','ProcessingFailure',coalesce(new.error_code,'lease_expired'),
 'Processing attempt '||new.attempt_number||' ended with '||new.outcome||' ('||coalesce(new.error_code,'lease_expired')||')',
 greatest(0,least(2147483647,extract(epoch from (new.finished_at-new.started_at))*1000))::int
 from public.document_processing_jobs j left join auth.users u on u.id=j.requested_by where j.id=new.job_id
 on conflict(reference_id) do nothing;
 return new;
exception when others then
 raise warning 'worker_diagnostic_unavailable';
 return new;
end $$;
revoke all on function silora_private.capture_worker_failure() from public,anon,authenticated;
create trigger capture_worker_failure after update of outcome on public.document_processing_attempts
 for each row when(old.outcome is null and new.outcome in ('failed','retry','expired')) execute function silora_private.capture_worker_failure();

create view silora_private.processing_health with (security_invoker=true) as
 select count(*) filter(where status='pending') pending,
 count(*) filter(where status='processing') running,
 count(*) filter(where status='processing' and lease_until<now()) expired_leases,
 max(now()-created_at) filter(where status='pending' and next_attempt_at<=now()) oldest_due,
 count(*) filter(where status='failed' and updated_at>now()-interval '1 hour') failed_last_hour
 from public.document_processing_jobs;
revoke all on silora_private.processing_health from public,anon,authenticated,service_role;

create function public.dashboard_overview(target uuid) returns jsonb language sql stable security invoker set search_path='' as $$
 select jsonb_build_object('metrics',public.case_metrics(target),
 'recent_cases',coalesce((select jsonb_agg(to_jsonb(c) order by c.updated_at desc,c.id) from
 (select * from public.cases where workspace_id=target order by updated_at desc,id limit 5)c),'[]'),
 'activity',coalesce((select jsonb_agg(to_jsonb(e) order by e.occurred_at desc,e.id desc) from
 (select * from public.timeline_events where workspace_id=target order by occurred_at desc,id desc limit 6)e),'[]'))
$$;
revoke all on function public.dashboard_overview(uuid) from public,anon;
grant execute on function public.dashboard_overview(uuid) to authenticated;
create function public.operations_ready() returns boolean language sql stable security definer set search_path='' as $$
 select to_regclass('silora_private.application_errors') is not null and to_regclass('silora_private.investigation_turns') is not null
$$;
revoke all on function public.operations_ready() from public,anon,authenticated;
grant execute on function public.operations_ready() to service_role;
