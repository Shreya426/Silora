-- Run as an authorized database operator. No email or request payloads in aggregates.
begin read only;
set local statement_timeout = '5s';
select * from silora_private.processing_health;
select source, error_code, count(*) as failures, max(occurred_at) as latest,
       percentile_disc(0.95) within group (order by duration_ms) as failure_p95_ms
from silora_private.application_errors
where occurred_at >= now() - interval '1 hour'
group by source,error_code order by failures desc;
select state, count(*) as connections,
       max(now() - query_start) filter (where state='active') as longest_active
from pg_stat_activity where datname=current_database() and pid<>pg_backend_pid()
group by state;
commit;
