-- Tenant-safe initial schema. Membership mutation is restricted to trusted backend service role.
create extension if not exists pgcrypto;
create table public.workspaces(id uuid primary key default gen_random_uuid(),name text not null check(length(trim(name)) between 1 and 160),created_by uuid not null references auth.users(id),created_at timestamptz not null default now());
create table public.workspace_members(workspace_id uuid not null references public.workspaces(id) on delete cascade,user_id uuid not null references auth.users(id) on delete cascade,role text not null check(role in ('owner','admin','member','viewer')),created_at timestamptz not null default now(),primary key(workspace_id,user_id));
create index workspace_members_user_idx on public.workspace_members(user_id,workspace_id);
create function public.is_workspace_member(target uuid) returns boolean language sql stable security definer set search_path='' as $$ select exists(select 1 from public.workspace_members m where m.workspace_id=target and m.user_id=(select auth.uid())) $$;
revoke all on function public.is_workspace_member(uuid) from public, anon;
grant execute on function public.is_workspace_member(uuid) to authenticated;
create function public.is_workspace_admin(target uuid) returns boolean language sql stable security definer set search_path='' as $$ select exists(select 1 from public.workspace_members m where m.workspace_id=target and m.user_id=(select auth.uid()) and m.role in ('owner','admin')) $$;
revoke all on function public.is_workspace_admin(uuid) from public, anon;
grant execute on function public.is_workspace_admin(uuid) to authenticated;
create table public.cases(id uuid primary key default gen_random_uuid(),workspace_id uuid not null references public.workspaces(id) on delete cascade,title text not null,buyer_name text,supplier_name text,currency char(3) not null default 'INR',status text not null default 'open' check(status in ('open','processing','review','resolved','archived')),created_by uuid not null references auth.users(id),created_at timestamptz not null default now(),updated_at timestamptz not null default now(),unique(workspace_id,id));
create index cases_workspace_updated_idx on public.cases(workspace_id,updated_at desc);
create table public.documents(id uuid primary key default gen_random_uuid(),workspace_id uuid not null,case_id uuid not null,object_key text not null unique,original_name text not null,media_type text not null,size_bytes bigint not null check(size_bytes>0),sha256 char(64) not null,document_type text,status text not null default 'uploaded' check(status in ('uploaded','processing','review','failed','deleted')),uploaded_by uuid not null references auth.users(id),created_at timestamptz not null default now(),deleted_at timestamptz,unique(workspace_id,id),foreign key(workspace_id,case_id) references public.cases(workspace_id,id) on delete cascade);
create index documents_case_idx on public.documents(workspace_id,case_id,created_at);
create table public.transactions(id uuid primary key default gen_random_uuid(),workspace_id uuid not null,case_id uuid not null,reference text,event_date date,amount numeric(18,2),currency char(3) not null default 'INR',description text,created_at timestamptz not null default now(),unique(workspace_id,id),foreign key(workspace_id,case_id) references public.cases(workspace_id,id) on delete cascade);
create table public.extracted_facts(id uuid primary key default gen_random_uuid(),workspace_id uuid not null,case_id uuid not null,document_id uuid not null,transaction_id uuid,fact_type text not null,raw_value jsonb not null,normalized_value jsonb,source_locator jsonb not null,extraction_method text not null,extractor_version text not null,confidence numeric(5,4) check(confidence between 0 and 1),review_status text not null default 'pending' check(review_status in ('pending','accepted','corrected','rejected')),reviewed_by uuid references auth.users(id),reviewed_at timestamptz,created_at timestamptz not null default now(),unique(workspace_id,id),foreign key(workspace_id,case_id) references public.cases(workspace_id,id) on delete cascade,foreign key(workspace_id,document_id) references public.documents(workspace_id,id) on delete cascade,foreign key(workspace_id,transaction_id) references public.transactions(workspace_id,id));
create index facts_case_type_idx on public.extracted_facts(workspace_id,case_id,fact_type);
create table public.discrepancies(id uuid primary key default gen_random_uuid(),workspace_id uuid not null,case_id uuid not null,rule_code text not null,status text not null default 'open' check(status in ('open','confirmed','dismissed','resolved')),severity text not null default 'medium' check(severity in ('low','medium','high')),summary text not null,details jsonb not null default '{}'::jsonb,detected_at timestamptz not null default now(),unique(workspace_id,id),foreign key(workspace_id,case_id) references public.cases(workspace_id,id) on delete cascade);
create table public.evidence_links(id uuid primary key default gen_random_uuid(),workspace_id uuid not null,case_id uuid not null,fact_id uuid,discrepancy_id uuid,relation text not null check(relation in ('supports','contradicts','context_for','derived_from')),source_document_id uuid,source_locator jsonb not null default '{}'::jsonb,note text,created_at timestamptz not null default now(),check(fact_id is not null or discrepancy_id is not null),foreign key(workspace_id,case_id) references public.cases(workspace_id,id) on delete cascade,foreign key(workspace_id,fact_id) references public.extracted_facts(workspace_id,id) on delete cascade,foreign key(workspace_id,discrepancy_id) references public.discrepancies(workspace_id,id) on delete cascade,foreign key(workspace_id,source_document_id) references public.documents(workspace_id,id) on delete cascade);
create index evidence_case_idx on public.evidence_links(workspace_id,case_id);
create table public.timeline_events(id uuid primary key default gen_random_uuid(),workspace_id uuid not null,case_id uuid not null,event_type text not null,occurred_at timestamptz not null,actor_id uuid references auth.users(id),payload jsonb not null default '{}'::jsonb,created_at timestamptz not null default now(),foreign key(workspace_id,case_id) references public.cases(workspace_id,id) on delete cascade);
create index timeline_case_time_idx on public.timeline_events(workspace_id,case_id,occurred_at);
create table public.investigation_reports(id uuid primary key default gen_random_uuid(),workspace_id uuid not null,case_id uuid not null,version integer not null check(version>0),status text not null default 'generated' check(status in ('generated','failed','deleted')),object_key text,content_hash char(64),generated_by uuid references auth.users(id),created_at timestamptz not null default now(),unique(workspace_id,case_id,version),foreign key(workspace_id,case_id) references public.cases(workspace_id,id) on delete cascade);
create table public.fact_review_events(id uuid primary key default gen_random_uuid(),workspace_id uuid not null,fact_id uuid not null,reviewer_id uuid not null references auth.users(id),action text not null check(action in ('accepted','corrected','rejected')),prior_value jsonb,new_value jsonb,note text,created_at timestamptz not null default now(),foreign key(workspace_id,fact_id) references public.extracted_facts(workspace_id,id) on delete cascade);
create index review_fact_idx on public.fact_review_events(workspace_id,fact_id,created_at);
create policy workspace_read on public.workspaces for select to authenticated using(public.is_workspace_member(id));
create policy workspace_create on public.workspaces for insert to authenticated with check(created_by=(select auth.uid()));
create policy membership_read on public.workspace_members for select to authenticated using(public.is_workspace_member(workspace_id));
-- No direct authenticated INSERT/UPDATE/DELETE on memberships. Trusted backend service role provisions members.
create function public.create_workspace(workspace_name text) returns uuid language plpgsql security definer set search_path='' as $$
declare new_id uuid;
begin
 if auth.uid() is null then raise exception 'authentication required' using errcode='42501'; end if;
 insert into public.workspaces(name,created_by) values(trim(workspace_name),(select auth.uid())) returning id into new_id;
 insert into public.workspace_members(workspace_id,user_id,role) values(new_id,(select auth.uid()),'owner');
 return new_id;
end $$;
revoke all on function public.create_workspace(text) from public, anon;
grant execute on function public.create_workspace(text) to authenticated;

do $$ declare t text; begin
 foreach t in array array['cases','documents','transactions','extracted_facts','discrepancies','evidence_links','timeline_events','investigation_reports','fact_review_events'] loop
  execute format('alter table public.%I enable row level security',t);
  execute format('create policy tenant_select on public.%I for select to authenticated using(public.is_workspace_member(workspace_id))',t);
  execute format('create policy tenant_insert on public.%I for insert to authenticated with check(public.is_workspace_member(workspace_id))',t);
  execute format('create policy tenant_update on public.%I for update to authenticated using(public.is_workspace_member(workspace_id)) with check(public.is_workspace_member(workspace_id))',t);
  execute format('create policy tenant_delete on public.%I for delete to authenticated using(public.is_workspace_member(workspace_id))',t);
 end loop; end $$;

insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values('silora-documents','silora-documents',false,25000000,array['application/pdf','image/png','image/jpeg','text/csv','application/vnd.openxmlformats-officedocument.wordprocessingml.document','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'])
on conflict(id) do update set public=false,file_size_limit=excluded.file_size_limit,allowed_mime_types=excluded.allowed_mime_types;
create policy silora_object_read on storage.objects for select to authenticated using(bucket_id='silora-documents' and public.is_workspace_member((storage.foldername(name))[1]::uuid));
create policy silora_object_insert on storage.objects for insert to authenticated with check(bucket_id='silora-documents' and public.is_workspace_member((storage.foldername(name))[1]::uuid));
create policy silora_object_delete on storage.objects for delete to authenticated using(bucket_id='silora-documents' and public.is_workspace_admin((storage.foldername(name))[1]::uuid));
-- Object name format begins with workspace UUID. API additionally authorizes each case/document and issues short-lived signed URLs.
