-- Caller writes go through scoped RPCs. No worker login or execution is provisioned here.
create table public.document_processing_jobs (
 id uuid primary key default gen_random_uuid(),
 workspace_id uuid not null, case_id uuid not null, document_id uuid not null,
 requested_by uuid not null references auth.users(id),
 request_key uuid not null, pipeline_version text not null check(pipeline_version ~ '^[A-Za-z0-9._-]{1,100}$'),
 source_sha256 text not null check(source_sha256 ~ '^[a-f0-9]{64}$'),
 status text not null default 'pending' check(status in
 ('pending','processing','completed','partially_completed','failed','cancelled')),
 attempt_count integer not null default 0, max_attempts integer not null default 3 check(max_attempts between 1 and 10),
 next_attempt_at timestamptz not null default now(),
 lease_owner uuid, lease_until timestamptz,
 error_code text check(error_code ~ '^[a-z_]{1,64}$'),
 started_at timestamptz, finished_at timestamptz,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
 foreign key(workspace_id,case_id,document_id) references public.documents(workspace_id,case_id,id) on delete restrict,
 unique(workspace_id,case_id,document_id,id),
 unique(workspace_id,document_id,request_key),
 check(attempt_count between 0 and max_attempts),
 check((attempt_count=0)=(started_at is null)),
 check(status<>'pending' or attempt_count<max_attempts),
 check((status='processing')=(lease_owner is not null) and (lease_owner is null)=(lease_until is null)),
 check((status in ('failed','completed','partially_completed','cancelled'))=(finished_at is not null)),
 check(status<>'failed' or error_code is not null)
);
create unique index processing_active on public.document_processing_jobs(workspace_id,document_id,pipeline_version)
 where status in ('pending','processing');
create index processing_due on public.document_processing_jobs(next_attempt_at,id) where status='pending';
create index processing_expired on public.document_processing_jobs(lease_until,id) where status='processing';
create index processing_history on public.document_processing_jobs(workspace_id,document_id,created_at desc,id);

create table public.document_processing_attempts (
 id uuid primary key default gen_random_uuid(),
 workspace_id uuid not null, case_id uuid not null, document_id uuid not null, job_id uuid not null,
 attempt_number integer not null check(attempt_number>0),
 worker_id uuid not null, outcome text check(outcome in
 ('completed','partially_completed','failed','cancelled','expired','retry')),
 error_code text check(error_code ~ '^[a-z_]{1,64}$'),
 started_at timestamptz not null default clock_timestamp(), finished_at timestamptz,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
 unique(job_id,attempt_number),
 foreign key(workspace_id,case_id,document_id,job_id)
 references public.document_processing_jobs(workspace_id,case_id,document_id,id),
 check((outcome is null)=(finished_at is null)), check(finished_at>=started_at)
);
create unique index processing_one_attempt on public.document_processing_attempts(job_id) where finished_at is null;

create table public.document_extractions (
 id uuid primary key default gen_random_uuid(),
 workspace_id uuid not null, case_id uuid not null, document_id uuid not null, job_id uuid not null unique,
 version integer not null check(version>0), schema_version integer not null check(schema_version>0),
 missing_fields text[] not null default '{}', validation_errors jsonb not null default '[]'
 check(jsonb_typeof(validation_errors)='array'),
 review_revision integer not null default 0 check(review_revision>=0),
 created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
 foreign key(workspace_id,case_id,document_id,job_id)
 references public.document_processing_jobs(workspace_id,case_id,document_id,id),
 unique(workspace_id,case_id,document_id,id),
 unique(workspace_id,document_id,version), unique(workspace_id,document_id,id)
);
create table public.document_classifications (
 extraction_id uuid primary key, workspace_id uuid not null, case_id uuid not null, document_id uuid not null,
 category text check(category in ('invoice','receipt','bank_statement','purchase_order','delivery_challan',
 'credit_note','debit_note','payment_proof','contract','other')),
 decision text not null check(decision in ('known','unknown','ambiguous')),
 indicators text[] not null default '{}',
 confidence numeric(5,4) check(confidence between 0 and 1), confidence_reason text,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
 foreign key(workspace_id,case_id,document_id,extraction_id)
 references public.document_extractions(workspace_id,case_id,document_id,id),
 check((decision='known')=(category is not null)),
 check((confidence is null)=(confidence_reason is not null)),
 check(length(trim(confidence_reason)) between 1 and 256)
);

alter table public.extracted_facts
 add column extraction_id uuid,
 add column row_index integer check(row_index>=0),
 add column confidence_reason text,
 add foreign key(workspace_id,case_id,document_id,extraction_id)
 references public.document_extractions(workspace_id,case_id,document_id,id),
 add unique(workspace_id,extraction_id,id),
 drop constraint provenance_required,
 add constraint provenance_required check(
  jsonb_typeof(source_locator)='object' and source_locator<>'{}'::jsonb
  and trim(extraction_method)<>'' and trim(extractor_version)<>''
  and ((confidence is not null and confidence_reason is null) or
   (confidence is null and extraction_id is not null and confidence_reason is not null
    and length(trim(confidence_reason)) between 1 and 256))
  and (extraction_id is null or (trim(fact_type)<>'' and jsonb_typeof(raw_value)='string' and length(raw_value #>> '{}') between 1 and 16384
    and (normalized_value is null or jsonb_typeof(normalized_value) in ('string','boolean','number'))
    and coalesce(case source_locator->>'kind'
     when 'page' then (source_locator->>'page') ~ '^[1-9][0-9]*$'
     when 'cell' then (source_locator->>'row') ~ '^[1-9][0-9]*$' and (source_locator->>'column') ~ '^[1-9][0-9]*$'
     when 'paragraph' then (source_locator->>'paragraph') ~ '^[1-9][0-9]*$'
     else false end,false)
    and transaction_id is null and review_status='pending' and reviewed_by is null and reviewed_at is null))
 ) not valid;
create unique index extraction_field_occurrence on public.extracted_facts(extraction_id,fact_type,coalesce(row_index,-1))
 where extraction_id is not null;

alter table public.review_history
 add column extraction_id uuid, add column revision integer, add column document_id uuid,
 add foreign key(workspace_id,document_id,extraction_id) references public.document_extractions(workspace_id,document_id,id),
 add check((document_id is null)=(extraction_id is null)),
 add foreign key(workspace_id,extraction_id,fact_id) references public.extracted_facts(workspace_id,extraction_id,id),
 add check((revision is null)=(extraction_id is null) and (revision is null or revision>0)),
 add unique(extraction_id,revision);
alter policy append_review on public.review_history with check(
 reviewer_id=(select auth.uid()) and silora_private.my_role(workspace_id) in ('owner','admin','reviewer')
 and extraction_id is null and exists(select 1 from public.extracted_facts f
  where f.workspace_id=review_history.workspace_id and f.id=review_history.fact_id and f.extraction_id is null));

create table public.document_extraction_reviews (
 id uuid primary key default gen_random_uuid(),
 workspace_id uuid not null, case_id uuid not null, document_id uuid not null, extraction_id uuid not null,
 reviewer_id uuid not null references auth.users(id), revision integer not null check(revision>0),
 action text not null check(action in ('confirmed','rejected')), note text check(length(note)<=1000),
 created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
 foreign key(workspace_id,case_id,document_id,extraction_id)
 references public.document_extractions(workspace_id,case_id,document_id,id),
 unique(extraction_id,revision)
);

do $$ declare relation_name text;
begin
 foreach relation_name in array array['document_processing_jobs','document_processing_attempts',
 'document_extractions','document_classifications','document_extraction_reviews'] loop
  execute format('alter table public.%I enable row level security',relation_name);
  execute format('revoke all on public.%I from public,anon,authenticated',relation_name);
  execute format('create policy member_read on public.%I for select to authenticated
    using(public.is_workspace_member(workspace_id))',relation_name);
  execute format('create trigger touch before update on public.%I for each row execute function silora_private.touch()',relation_name);
 end loop;
end $$;
grant select on public.document_extractions,public.document_classifications,public.document_extraction_reviews to authenticated;
grant select(id,workspace_id,case_id,document_id,requested_by,request_key,pipeline_version,source_sha256,
 status,attempt_count,max_attempts,next_attempt_at,error_code,started_at,finished_at,created_at,updated_at)
 on public.document_processing_jobs to authenticated;
grant select(id,workspace_id,case_id,document_id,job_id,attempt_number,outcome,error_code,started_at,finished_at,created_at,updated_at)
 on public.document_processing_attempts to authenticated;

-- Job row locks serialize transitions. attempt_count is the monotonically increasing lease generation.
create function silora_private.guard_processing_job() returns trigger language plpgsql set search_path='' as $$
declare stamp timestamptz:=clock_timestamp();
begin
 if tg_op='INSERT' then
  if new.status<>'pending' or new.attempt_count<>0 then raise check_violation; end if;
  return new;
 end if;
 if (new.workspace_id,new.case_id,new.document_id,new.id,new.requested_by,new.request_key,new.source_sha256,
     new.pipeline_version,new.max_attempts,new.created_at)
 is distinct from (old.workspace_id,old.case_id,old.document_id,old.id,old.requested_by,old.request_key,
     old.source_sha256,old.pipeline_version,old.max_attempts,old.created_at)
 or old.status not in ('pending','processing') then raise check_violation; end if;
 new.started_at:=old.started_at;
 new.attempt_count:=old.attempt_count;
 if new.status='processing' then
  if new.lease_until is null or new.lease_until<=stamp or new.lease_owner is null then raise check_violation; end if;
  if old.status='processing' then
   if old.lease_owner<>new.lease_owner or old.lease_until<=stamp or new.lease_until<=old.lease_until
   then raise check_violation; end if;
  else
   if old.next_attempt_at>stamp then raise check_violation; end if;
   new.attempt_count:=old.attempt_count+1;
   new.started_at:=coalesce(old.started_at,stamp);
   new.error_code:=null;
   insert into public.document_processing_attempts(workspace_id,case_id,document_id,job_id,attempt_number,worker_id,started_at)
    values(new.workspace_id,new.case_id,new.document_id,new.id,new.attempt_count,new.lease_owner,stamp);
  end if;
  return new;
 end if;
 if old.status='pending' and new.status<>'cancelled' then raise check_violation; end if;
 if old.status='processing' then
  if new.status='pending' and (new.error_code is null or new.next_attempt_at<old.next_attempt_at) then raise check_violation; end if;
  if new.status in ('completed','partially_completed') and (old.lease_until<=stamp or not exists(
    select 1 from public.document_extractions e join public.document_classifications c on c.extraction_id=e.id
    where e.job_id=old.id)) then raise check_violation; end if;
  update public.document_processing_attempts set finished_at=stamp,error_code=new.error_code,
   outcome=case when old.lease_until<=stamp and new.status in ('pending','failed') then 'expired'
    when new.status='pending' then 'retry' else new.status end
   where job_id=old.id and attempt_number=old.attempt_count and finished_at is null;
  if not found then raise check_violation; end if;
 end if;
 new.lease_until:=null; new.lease_owner:=null;
 if new.status<>'pending' then new.finished_at:=stamp; end if;
 return new;
end $$;
create trigger job_transition before insert or update on public.document_processing_jobs
 for each row execute function silora_private.guard_processing_job();

-- Only these caller functions may enqueue, cancel or append reviews.
create function public.enqueue_document(p_workspace uuid,p_document uuid,p_request uuid,p_pipeline text)
returns uuid language plpgsql security definer set search_path='' as $$
declare original public.documents; existing public.document_processing_jobs; result uuid;
begin
 if coalesce(silora_private.my_role(p_workspace),'') not in ('owner','admin','member') then raise insufficient_privilege; end if;
 select d.* into original from public.documents d join public.cases c on c.workspace_id=d.workspace_id and c.id=d.case_id
 where d.workspace_id=p_workspace and d.id=p_document and d.deleted_at is null and d.status<>'deleted'
 and c.status not in ('resolved','archived') for update of d for share of c;
 if not found then raise insufficient_privilege; end if;
 select * into existing from public.document_processing_jobs where workspace_id=p_workspace and document_id=p_document and request_key=p_request;
 if found then
  if existing.pipeline_version<>p_pipeline then raise unique_violation; end if;
  return existing.id;
 end if;
 insert into public.document_processing_jobs(workspace_id,case_id,document_id,requested_by,request_key,pipeline_version,source_sha256)
 values(p_workspace,original.case_id,p_document,auth.uid(),p_request,p_pipeline,original.sha256) returning id into result;
 return result;
end $$;

create function public.cancel_document_processing(p_workspace uuid,p_document uuid,p_job uuid)
returns uuid language plpgsql security definer set search_path='' as $$
begin
 update public.document_processing_jobs set status='cancelled',error_code=null
 where workspace_id=p_workspace and document_id=p_document and id=p_job and status in ('pending','processing')
 and public.is_workspace_member(p_workspace)
 and (requested_by=auth.uid() or silora_private.my_role(p_workspace) in ('owner','admin'));
 if not found then raise insufficient_privilege; end if;
 return p_job;
end $$;

create function public.review_document_extraction(p_workspace uuid,p_document uuid,p_extraction uuid,
 p_expected integer,p_action text,p_fact uuid default null,p_value jsonb default null,p_note text default null)
returns integer language plpgsql security definer set search_path='' as $$
declare target public.document_extractions; previous jsonb;
begin
 if coalesce(silora_private.my_role(p_workspace),'') not in ('owner','admin','reviewer') then raise insufficient_privilege; end if;
 perform d.id from public.documents d join public.cases c
 on c.id=d.case_id and c.workspace_id=d.workspace_id where d.workspace_id=p_workspace and d.id=p_document
 and d.deleted_at is null and d.status<>'deleted' and c.status not in ('resolved','archived') for update of d for share of c;
 if not found then raise insufficient_privilege; end if;
 select * into target from public.document_extractions where workspace_id=p_workspace and document_id=p_document
 order by version desc limit 1 for update;
 if not found or target.id is distinct from p_extraction or target.review_revision is distinct from p_expected
 then raise sqlstate 'PT409' using message='Reload the current extraction.'; end if;
 if length(p_note)>1000 or (p_action='corrected') is distinct from (p_value is not null)
 or p_value='null'::jsonb or pg_column_size(p_value)>16384 then raise check_violation; end if;
 update public.document_extractions set review_revision=review_revision+1 where id=target.id;
 if p_fact is null then
  insert into public.document_extraction_reviews(workspace_id,case_id,document_id,extraction_id,reviewer_id,revision,action,note)
   values(p_workspace,target.case_id,p_document,target.id,auth.uid(),p_expected+1,p_action,p_note);
 else
  select coalesce((select h.new_value from public.review_history h where h.fact_id=f.id and h.action='corrected'
    order by h.revision desc limit 1),f.normalized_value,f.raw_value) into previous
    from public.extracted_facts f where f.extraction_id=target.id and f.id=p_fact;
  if not found then raise insufficient_privilege; end if;
  if p_action='corrected' and (jsonb_typeof(previous)<>jsonb_typeof(p_value)
    or jsonb_typeof(p_value) not in ('string','number','boolean') or trim(p_value #>> '{}')='')
    then raise check_violation; end if;
  insert into public.review_history(workspace_id,document_id,extraction_id,fact_id,reviewer_id,revision,action,prior_value,new_value,note)
   values(p_workspace,p_document,target.id,p_fact,auth.uid(),p_expected+1,p_action,previous,p_value,p_note);
 end if;
 return p_expected+1;
end $$;

revoke all on function public.enqueue_document(uuid,uuid,uuid,text),
 public.cancel_document_processing(uuid,uuid,uuid),
 public.review_document_extraction(uuid,uuid,uuid,integer,text,uuid,jsonb,text) from public,anon,authenticated;
grant execute on function public.enqueue_document(uuid,uuid,uuid,text),
 public.cancel_document_processing(uuid,uuid,uuid),
 public.review_document_extraction(uuid,uuid,uuid,integer,text,uuid,jsonb,text) to authenticated;

-- Private database primitives only. A future coordinator must present the owner and generation.
create function silora_private.claim_document_job(p_owner uuid,p_seconds integer)
returns setof public.document_processing_jobs language sql set search_path='' as $$
 with candidate as (
  select j.id from public.document_processing_jobs j
  join public.workspace_memberships m on m.workspace_id=j.workspace_id and m.user_id=j.requested_by
  join public.cases c on c.id=j.case_id
  join public.documents d on d.id=j.document_id
  where j.status='pending' and j.next_attempt_at<=clock_timestamp() and p_seconds between 1 and 3600
   and m.active and m.role in ('owner','admin','member') and c.status not in ('resolved','archived')
   and d.deleted_at is null and d.status<>'deleted' and d.sha256=j.source_sha256
  order by j.next_attempt_at,j.id limit 1 for update of j skip locked
 )
 update public.document_processing_jobs j set status='processing',lease_owner=p_owner,
  lease_until=clock_timestamp()+make_interval(secs=>p_seconds)
 from candidate where candidate.id=j.id returning j.*
$$;
create function silora_private.recover_document_job(p_job uuid) returns boolean
language plpgsql set search_path='' as $$
begin
 update public.document_processing_jobs set
 status=case when attempt_count>=max_attempts then 'failed' else 'pending' end,
 error_code='lease_expired',next_attempt_at=clock_timestamp()
 where id=p_job and status='processing' and lease_until<=clock_timestamp();
 return found;
end $$;

create function silora_private.record_processing_error(p_job uuid,p_owner uuid,p_attempt integer,
 p_code text,p_retry_seconds integer default null) returns boolean language plpgsql set search_path='' as $$
begin
 if p_code is null or p_retry_seconds not between 0 and 86400 then raise check_violation; end if;
 update public.document_processing_jobs set error_code=p_code,
 status=case when p_retry_seconds is null or attempt_count>=max_attempts then 'failed' else 'pending' end,
 next_attempt_at=clock_timestamp()+make_interval(secs=>coalesce(p_retry_seconds,0))
 where id=p_job and lease_owner=p_owner and attempt_count=p_attempt
 and status='processing' and lease_until>clock_timestamp();
 return found;
end $$;
create function silora_private.renew_document_lease(p_job uuid,p_owner uuid,p_attempt integer,p_seconds integer)
returns boolean language plpgsql set search_path='' as $$
begin
 update public.document_processing_jobs set lease_until=clock_timestamp()+make_interval(secs=>p_seconds)
 where id=p_job and lease_owner=p_owner and attempt_count=p_attempt and status='processing'
 and lease_until>clock_timestamp() and p_seconds between 1 and 3600
 and lease_until<clock_timestamp()+make_interval(secs=>p_seconds);
 return found;
end $$;

create function silora_private.publish_document_extraction(p_job uuid,p_owner uuid,p_attempt integer,
 p_status text,p_schema integer,p_classification jsonb,p_fields jsonb,p_missing text[],p_errors jsonb)
returns uuid language plpgsql set search_path='' as $$
declare job public.document_processing_jobs; result uuid;
begin
 select * into job from public.document_processing_jobs where id=p_job and status='processing'
 and lease_owner=p_owner and attempt_count=p_attempt and lease_until>clock_timestamp() for update;
 if not found then raise insufficient_privilege; end if;
 perform 1 from public.documents d join public.cases c on c.id=d.case_id
 join public.workspace_memberships m on m.workspace_id=d.workspace_id and m.user_id=job.requested_by
 where d.id=job.document_id and d.workspace_id=job.workspace_id and d.sha256=job.source_sha256
 and d.deleted_at is null and d.status<>'deleted' and c.status not in ('resolved','archived')
 and m.active and m.role in ('owner','admin','member') for update of d for share of c,m;
 if not found then raise insufficient_privilege; end if;
 if p_status is null or p_status not in ('completed','partially_completed') or jsonb_typeof(p_fields) is distinct from 'array'
 or jsonb_array_length(p_fields)>10000 or (p_status='completed' and
 (jsonb_array_length(p_fields)=0 or cardinality(p_missing)>0 or p_errors<>'[]'::jsonb or p_classification->>'decision'<>'known'))
 then raise check_violation; end if;
 insert into public.document_extractions(workspace_id,case_id,document_id,job_id,version,schema_version,missing_fields,validation_errors)
 select job.workspace_id,job.case_id,job.document_id,p_job,coalesce(max(version),0)+1,p_schema,p_missing,p_errors
 from public.document_extractions where workspace_id=job.workspace_id and document_id=job.document_id returning id into result;
 insert into public.document_classifications(workspace_id,case_id,document_id,extraction_id,category,decision,indicators,confidence,confidence_reason)
 select job.workspace_id,job.case_id,job.document_id,result,x.category,x.decision,coalesce(x.indicators,'{}'),x.confidence,x.confidence_reason
 from jsonb_to_record(p_classification) as x(category text,decision text,indicators text[],confidence numeric,confidence_reason text);
 insert into public.extracted_facts(workspace_id,case_id,document_id,extraction_id,fact_type,row_index,raw_value,
 normalized_value,source_locator,extraction_method,extractor_version,confidence,confidence_reason)
 select job.workspace_id,job.case_id,job.document_id,result,x.fact_type,x.row_index,x.raw_value,x.normalized_value,
 x.source_locator,x.extraction_method,job.pipeline_version,x.confidence,x.confidence_reason
 from jsonb_to_recordset(p_fields) as x(fact_type text,row_index int,raw_value jsonb,normalized_value jsonb,
 source_locator jsonb,extraction_method text,confidence numeric,confidence_reason text);
 update public.document_processing_jobs set status=p_status where id=p_job;
 return result;
end $$;

create function silora_private.preserve_extraction() returns trigger language plpgsql set search_path='' as $$
begin
 if tg_table_name='document_extractions' and tg_op='UPDATE' then
  if new.review_revision=old.review_revision+1 and (to_jsonb(new)-'updated_at'-'review_revision')=
   (to_jsonb(old)-'updated_at'-'review_revision') then return new; end if;
 end if;
 raise check_violation using message='Extraction history is immutable.';
end $$;
create trigger preserve_attempt before update or delete on public.document_processing_attempts
 for each row when (old.finished_at is not null) execute function silora_private.preserve_extraction();
create trigger preserve_machine_fact before update or delete on public.extracted_facts
 for each row when (old.extraction_id is not null) execute function silora_private.preserve_extraction();
create trigger preserve_field_review before update or delete on public.review_history
 for each row when (old.extraction_id is not null) execute function silora_private.preserve_extraction();
create trigger preserve_version before update or delete on public.document_extractions
 for each row execute function silora_private.preserve_extraction();
create trigger preserve_classification before update or delete on public.document_classifications
 for each row execute function silora_private.preserve_extraction();
create trigger preserve_decision before update or delete on public.document_extraction_reviews
 for each row execute function silora_private.preserve_extraction();
revoke all on function silora_private.record_processing_error(uuid,uuid,integer,text,integer),
 silora_private.renew_document_lease(uuid,uuid,integer,integer),
 silora_private.guard_processing_job(),silora_private.preserve_extraction(),
 silora_private.claim_document_job(uuid,integer),silora_private.recover_document_job(uuid),
 silora_private.publish_document_extraction(uuid,uuid,integer,text,integer,jsonb,jsonb,text[],jsonb)
 from public,anon,authenticated;
