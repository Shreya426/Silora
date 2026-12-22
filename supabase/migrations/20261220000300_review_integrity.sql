-- Validate the page map in the same transaction as worker publication.
create function silora_private.verify_page_map() returns trigger language plpgsql set search_path='' as $$
begin
 if exists (
  select 1 from public.extracted_facts f join public.document_classifications c using(extraction_id)
  where f.extraction_id=new.extraction_id and (
    split_part(f.fact_type,'.',1) is distinct from c.category or
    case when f.extraction_method='csv' then
      new.page_methods<>array['csv'] or f.source_locator->>'kind'<>'cell' or f.source_locator->>'page' is not null
    else new.page_methods[(f.source_locator->>'page')::integer] is distinct from f.extraction_method end
  )
 ) then raise check_violation; end if;
 return new;
end $$;
create trigger validate_page_map before insert on public.extraction_processing_metadata
 for each row execute function silora_private.verify_page_map();

-- Direct RPC callers must also supply canonical replacements.
create function silora_private.verify_replacement() returns trigger language plpgsql set search_path='' as $$
declare field text; replacement text:=new.new_value #>> '{}';
begin
 select substring(fact_type from '[^.]+$') into strict field from public.extracted_facts
 where id=new.fact_id and extraction_id=new.extraction_id and document_id=new.document_id and workspace_id=new.workspace_id;
 if length(replacement)>256 or replacement !~ '[^[:space:]]' or field='candidate'
 or (field in ('amount','total','subtotal','tax','rate','debit','credit','balance','cgst','sgst','igst')
     and replacement !~ '^[+-]?[0-9]{1,18}([.][0-9]{1,2})?$')
 or (field='quantity' and replacement !~ '^[+-]?[0-9]{1,14}([.][0-9]{1,6})?$')
 or (field='gstin' and replacement !~ '^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][A-Z0-9]Z[A-Z0-9]$')
 or (field='currency' and replacement not in ('INR','USD','EUR','GBP','AED','SGD','JPY','AUD','CAD','CHF','CNY','HKD','NZD','SAR','BDT','NPR','LKR'))
 then raise check_violation; end if;
 if right(field,5)='_date' then
  if replacement !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' or not isfinite(replacement::date) then raise check_violation; end if;
 end if;
 return new;
end $$;
create trigger validate_replacement before insert on public.review_history for each row
 when(new.extraction_id is not null and new.action='corrected') execute function silora_private.verify_replacement();
revoke all on function silora_private.verify_page_map(),silora_private.verify_replacement() from public,anon,authenticated;

create function public.document_summaries(p_workspace uuid,p_documents uuid[])
returns table(document_id uuid,job_id uuid,status text,requested_by uuid,attempt_count integer,
 max_attempts integer,error_code text,next_attempt_at timestamptz,category text,version integer,result_status text)
language sql stable security invoker set search_path='' as $$
 select d.id,j.id,j.status,j.requested_by,j.attempt_count,j.max_attempts,j.error_code,j.next_attempt_at,
 coalesce(c.category,c.decision),e.version,r.status
 from public.documents d
 left join lateral (select x.id,x.status,x.requested_by,x.attempt_count,x.max_attempts,x.error_code,x.next_attempt_at
 from public.document_processing_jobs x where x.workspace_id=p_workspace and x.document_id=d.id
 order by x.created_at desc,x.id desc limit 1) j on true
 left join lateral (select y.id,y.version,y.job_id from public.document_extractions y where y.workspace_id=p_workspace
 and y.document_id=d.id order by y.version desc limit 1) e on true
 left join public.document_classifications c on c.extraction_id=e.id
 left join public.document_processing_jobs r on r.id=e.job_id
 where d.workspace_id=p_workspace and d.id=any(p_documents) and cardinality(p_documents)<=15 and d.deleted_at is null
 and d.status<>'deleted' and public.is_workspace_member(p_workspace)
$$;
revoke all on function public.document_summaries(uuid,uuid[]) from public,anon;
grant execute on function public.document_summaries(uuid,uuid[]) to authenticated;

create view public.current_field_reviews with(security_invoker=true) as
 select distinct on (fact_id) workspace_id,document_id,extraction_id,fact_id,new_value,revision
 from public.review_history where extraction_id is not null and action='corrected'
 order by fact_id, revision desc;
revoke all on public.current_field_reviews from public,anon,authenticated;
grant select on public.current_field_reviews to authenticated;

-- A Storage broker can resolve a live ticket but cannot originate or change work.
create role silora_storage_broker nologin noinherit;
grant usage on schema silora_private to silora_storage_broker;
grant execute on function silora_private.processing_input(uuid,uuid,integer)
 to silora_storage_broker;
