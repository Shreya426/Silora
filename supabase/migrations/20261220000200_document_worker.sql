-- Additive local migration. The operator provisions a separate login with this role.
create role silora_document_worker nologin noinherit;
grant usage on schema silora_private to silora_document_worker;

create table public.extraction_processing_metadata(
 extraction_id uuid primary key,
 workspace_id uuid not null, case_id uuid not null, document_id uuid not null,
 page_count int not null check(page_count between 1 and 500),
 page_methods text[] not null,
 classification_method text not null check(length(classification_method) between 1 and 80),
 created_at timestamptz not null default now(),
 foreign key(workspace_id,case_id,document_id,extraction_id)
 references public.document_extractions(workspace_id,case_id,document_id,id),
 check(cardinality(page_methods)=page_count and page_methods <@ array['docling_parse','tesseract','csv'])
);
alter table public.extraction_processing_metadata enable row level security;
revoke all on public.extraction_processing_metadata from public,anon,authenticated;
grant select on public.extraction_processing_metadata to authenticated;
create policy extraction_metadata_read on public.extraction_processing_metadata for select to authenticated
 using(public.is_workspace_member(workspace_id));
create index processing_metadata_lookup on public.extraction_processing_metadata(workspace_id,document_id,extraction_id);

-- The scoped ticket contains the binding inputs only. Never accept a Storage key from a caller.
create function silora_private.processing_input(p_job uuid,p_owner uuid,p_attempt integer)
returns table(id uuid,workspace_id uuid,case_id uuid,original_name text,media_type text,size_bytes bigint,
 sha256 text,uploaded_by uuid,object_key text)
language sql security definer set search_path='' as $$
 select d.id,d.workspace_id,d.case_id,d.original_name,d.media_type,d.size_bytes,d.sha256::text,d.uploaded_by,d.object_key
 from public.document_processing_jobs j
 join public.documents d on (d.workspace_id,d.case_id,d.id)=(j.workspace_id,j.case_id,j.document_id)
 join public.cases c on c.id=d.case_id and c.workspace_id=d.workspace_id
 join public.workspace_memberships m on m.workspace_id=d.workspace_id and m.user_id=j.requested_by
 where j.id=p_job and j.lease_owner=p_owner and j.attempt_count=p_attempt and j.status='processing'
 and j.lease_until>clock_timestamp() and j.source_sha256=d.sha256 and d.deleted_at is null
 and d.status<>'deleted' and c.status not in ('resolved','archived')
 and m.active and m.role in ('owner','admin','member')
$$;

create function silora_private.take_processing_job(p_owner uuid,p_seconds integer,p_limit integer)
returns setof public.document_processing_jobs language plpgsql security definer set search_path='' as $$
declare stale record;
begin
 if p_limit not between 1 and 3 or p_limit is null then raise check_violation; end if;
 for stale in select id,attempt_count from public.document_processing_jobs where status='processing'
  and lease_until<=clock_timestamp() order by lease_until limit 20 for update skip locked loop
  if stale.attempt_count>=p_limit then
   update public.document_processing_jobs set status='failed',error_code='lease_expired' where id=stale.id;
  else
   perform silora_private.recover_document_job(stale.id);
  end if;
 end loop;
 -- End stranded requests after revocation, archival or removal.
 with revoked as (
  select j.id from public.document_processing_jobs j
  join public.documents d on d.id=j.document_id join public.cases c on c.id=j.case_id
  where j.status='pending' and (d.deleted_at is not null or d.status='deleted' or d.sha256<>j.source_sha256
   or c.status in ('resolved','archived') or not exists (
    select 1 from public.workspace_memberships m where m.workspace_id=j.workspace_id and m.user_id=j.requested_by
    and m.active and m.role in ('owner','admin','member')))
  limit 20 for update of j skip locked
 ) update public.document_processing_jobs j set status='cancelled',error_code='ineligible'
 from revoked where j.id=revoked.id;
 return query select * from silora_private.claim_document_job(p_owner,p_seconds);
end $$;

create function silora_private.heartbeat_processing_job(p_job uuid,p_owner uuid,p_attempt integer,p_seconds integer)
returns boolean language sql security definer set search_path='' as $$
 select case when exists(select 1 from silora_private.processing_input(p_job,p_owner,p_attempt))
 then silora_private.renew_document_lease(p_job,p_owner,p_attempt,p_seconds) else false end
$$;

create function silora_private.finish_processing_job(p_job uuid,p_owner uuid,p_attempt integer,
 p_status text,p_schema integer,p_classification jsonb,p_fields jsonb,p_missing text[],p_errors jsonb,
 p_methods text[],p_method text)
returns uuid language plpgsql security definer set search_path='' as $$
declare result uuid;
begin
 result:=silora_private.publish_document_extraction(p_job,p_owner,p_attempt,p_status,p_schema,
   p_classification,p_fields,p_missing,p_errors);
 insert into public.extraction_processing_metadata(extraction_id,workspace_id,case_id,document_id,page_count,page_methods,classification_method)
 select id,workspace_id,case_id,document_id,cardinality(p_methods),p_methods,p_method
 from public.document_extractions where id=result;
 return result;
end $$;

alter function silora_private.record_processing_error(uuid,uuid,integer,text,integer) security definer;
revoke all on function silora_private.take_processing_job(uuid,integer,integer),
 silora_private.processing_input(uuid,uuid,integer),
 silora_private.heartbeat_processing_job(uuid,uuid,integer,integer),
 silora_private.record_processing_error(uuid,uuid,integer,text,integer),
 silora_private.finish_processing_job(uuid,uuid,integer,text,integer,jsonb,jsonb,text[],jsonb,text[],text)
 from public,anon,authenticated;
grant execute on function silora_private.take_processing_job(uuid,integer,integer),
 silora_private.processing_input(uuid,uuid,integer),
 silora_private.heartbeat_processing_job(uuid,uuid,integer,integer),
 silora_private.record_processing_error(uuid,uuid,integer,text,integer),
 silora_private.finish_processing_job(uuid,uuid,integer,text,integer,jsonb,jsonb,text[],jsonb,text[],text)
 to silora_document_worker;
