-- Apply the entire migration chain before exposing the Data API.
alter table public.workspaces enable row level security;
alter table public.workspace_members enable row level security;
drop policy workspace_create on public.workspaces;
alter table public.workspace_members rename to workspace_memberships;
alter table public.fact_review_events rename to review_history;
alter table public.workspace_memberships
  drop constraint workspace_members_role_check,
  drop constraint workspace_members_pkey,
  add column id uuid primary key default gen_random_uuid(),
  add unique(workspace_id,user_id),
  add column active boolean not null default true;
-- A legacy viewer must not silently gain write access.
update public.workspace_memberships set role='member',active=false where role='viewer';
alter table public.workspace_memberships add check(role in ('owner','admin','reviewer','member'));
create unique index one_owner on public.workspace_memberships(workspace_id) where role='owner';
alter table public.workspace_memberships add check(role <> 'owner' or active);

create table public.profiles(
 id uuid primary key references auth.users(id) on delete cascade,
 display_name text check(length(trim(display_name)) between 1 and 100),
 created_at timestamptz not null default now()
);
alter table public.profiles enable row level security;
insert into public.profiles(id) select id from auth.users;
create schema if not exists silora_private;
revoke all on schema silora_private from public, anon, authenticated;
grant usage on schema silora_private to authenticated;

create function silora_private.new_profile() returns trigger language plpgsql
security definer set search_path='' as $$
begin
 insert into public.profiles(id) values(new.id);
 return new;
end $$;
revoke all on function silora_private.new_profile() from public,anon,authenticated;
create trigger provision_profile after insert on auth.users
 for each row execute function silora_private.new_profile();

create function silora_private.my_role(target uuid) returns text language sql stable
security definer set search_path='' as $$
 select role from public.workspace_memberships where workspace_id=target
 and user_id=(select auth.uid()) and active
$$;
revoke all on function silora_private.my_role(uuid) from public,anon;
grant execute on function silora_private.my_role(uuid) to authenticated;
create or replace function public.is_workspace_member(target uuid) returns boolean
language sql stable security invoker set search_path='' as $$
 select silora_private.my_role(target) is not null
$$;
create or replace function public.is_workspace_admin(target uuid) returns boolean
language sql stable security invoker set search_path='' as $$
 select silora_private.my_role(target) in ('owner','admin')
$$;
create or replace function public.create_workspace(workspace_name text) returns uuid
language plpgsql security definer set search_path='' as $$
declare new_id uuid; caller uuid := auth.uid();
begin
 if caller is null then raise exception 'authentication required' using errcode='42501'; end if;
 insert into public.workspaces(name,created_by) values(trim(workspace_name),caller) returning id into new_id;
 insert into public.workspace_memberships(workspace_id,user_id,role) values(new_id,caller,'owner');
 return new_id;
end $$;
revoke all on function public.create_workspace(text) from public,anon;
grant execute on function public.create_workspace(text) to authenticated;

alter table public.documents add unique(workspace_id,case_id,id),
 add constraint valid_document_key check(object_key ~ ('^'||workspace_id::text||'/'||case_id::text||'/[0-9a-f]{32}$')) not valid,
 add constraint valid_hash check(sha256 ~ '^[0-9a-f]{64}$') not valid;
alter table public.transactions add unique(workspace_id,case_id,id),
 add column revises_id uuid,
 add column revised_by uuid references auth.users(id) default auth.uid(),
 add column revision_reason text,
 add check(revises_id is null or (revises_id<>id and revised_by is not null and nullif(trim(revision_reason),'') is not null)),
 add unique(revises_id),
 add foreign key(workspace_id,case_id,revises_id) references public.transactions(workspace_id,case_id,id);
alter table public.extracted_facts add unique(workspace_id,case_id,id),
 add foreign key(workspace_id,case_id,document_id) references public.documents(workspace_id,case_id,id),
 add foreign key(workspace_id,case_id,transaction_id) references public.transactions(workspace_id,case_id,id),
 add column evidence_status text not null default 'unverified' check(evidence_status in ('unverified','supported','conflicting','missing')),
 add constraint provenance_required check(confidence is not null and jsonb_typeof(source_locator)='object' and source_locator<>'{}'::jsonb and trim(extraction_method)<>'' and trim(extractor_version)<>'') not valid;
alter table public.discrepancies add unique(workspace_id,case_id,id),
 add column created_at timestamptz not null default now();
alter table public.evidence_links
 add foreign key(workspace_id,case_id,fact_id) references public.extracted_facts(workspace_id,case_id,id),
 add foreign key(workspace_id,case_id,discrepancy_id) references public.discrepancies(workspace_id,case_id,id),
 add foreign key(workspace_id,case_id,source_document_id) references public.documents(workspace_id,case_id,id);
alter table public.investigation_reports add constraint report_path
 check(object_key ~ ('^'||workspace_id::text||'/'||case_id::text||'/[0-9a-f]{32}$')) not valid;
alter table public.review_history add constraint correction_value
 check(action<>'corrected' or new_value is not null) not valid;
create index facts_document on public.extracted_facts(workspace_id,case_id,document_id);
create index facts_transaction on public.extracted_facts(workspace_id,case_id,transaction_id);
create index links_fact on public.evidence_links(workspace_id,case_id,fact_id);
create index links_issue on public.evidence_links(workspace_id,case_id,discrepancy_id);
create index links_document on public.evidence_links(workspace_id,case_id,source_document_id);

create function silora_private.touch() returns trigger language plpgsql set search_path='' as $$
begin new.updated_at=statement_timestamp(); return new; end $$;
revoke all on function silora_private.touch() from public,anon,authenticated;
do $$ declare t text; begin
 foreach t in array array['profiles','workspaces','workspace_memberships','cases','documents','transactions','extracted_facts','discrepancies','evidence_links','timeline_events','investigation_reports','review_history'] loop
  execute format('revoke all on public.%I from public,anon,authenticated',t);
  execute format('grant select on public.%I to authenticated',t);
  if t <> 'cases' then
   execute format('alter table public.%I add updated_at timestamptz not null default now()',t);
  end if;
  execute format('create trigger touch before update on public.%I for each row execute function silora_private.touch()',t);
  if t not in ('profiles','workspaces','workspace_memberships') then
   execute format('drop policy tenant_insert on public.%I',t);
   execute format('drop policy tenant_update on public.%I',t);
   execute format('drop policy tenant_delete on public.%I',t);
  end if;
 end loop;
end $$;

grant update(display_name) on public.profiles to authenticated;
create policy own_profile on public.profiles for select to authenticated using(id=(select auth.uid()));
create policy edit_profile on public.profiles for update to authenticated
 using(id=(select auth.uid())) with check(id=(select auth.uid()));
grant update(name) on public.workspaces to authenticated;
create policy rename_workspace on public.workspaces for update to authenticated
 using(public.is_workspace_admin(id)) with check(public.is_workspace_admin(id));

grant insert(workspace_id,user_id,role),update(role,active),delete on public.workspace_memberships to authenticated;
create function silora_private.can_manage(target uuid, subject uuid, target_role text)
returns boolean language sql stable security invoker set search_path='' as $$
 select subject<>auth.uid() and target_role<>'owner' and
 (silora_private.my_role(target)='owner' or
 (silora_private.my_role(target)='admin' and target_role in ('member','reviewer')))
$$;
revoke all on function silora_private.can_manage(uuid,uuid,text) from public,anon;
grant execute on function silora_private.can_manage(uuid,uuid,text) to authenticated;
create policy add_member on public.workspace_memberships for insert to authenticated
 with check(silora_private.can_manage(workspace_id,user_id,role));
create policy edit_member on public.workspace_memberships for update to authenticated
 using(silora_private.can_manage(workspace_id,user_id,role))
 with check(silora_private.can_manage(workspace_id,user_id,role));
create policy remove_member on public.workspace_memberships for delete to authenticated
 using(silora_private.can_manage(workspace_id,user_id,role));

grant insert(workspace_id,title,buyer_name,supplier_name,created_by),update(title,status,buyer_name,supplier_name) on public.cases to authenticated;
create policy create_case on public.cases for insert to authenticated
 with check(created_by=(select auth.uid()) and silora_private.my_role(workspace_id) in ('owner','admin','member'));
create policy edit_case on public.cases for update to authenticated
 using(public.is_workspace_admin(workspace_id)) with check(public.is_workspace_admin(workspace_id));
grant insert(workspace_id,fact_id,reviewer_id,action,new_value,note) on public.review_history to authenticated;
create policy append_review on public.review_history for insert to authenticated
 with check(reviewer_id=(select auth.uid()) and silora_private.my_role(workspace_id) in ('owner','admin','reviewer'));
-- All other evidence mutations and destructive cascades are default-denied.
