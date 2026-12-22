-- Additive Phase 3 schema. Existing references and historical status values are preserved.
alter table public.workspaces
 add column business_type text, add column industry text, add column country text default 'India',
 add column state text, add column city text, add column gstin text,
 add column contact_email text, add column contact_phone text,
 add check (gstin is null or gstin ~ '^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]$'),
 add check (length(coalesce(business_type,'')||coalesce(industry,'')||coalesce(country,'')||
 coalesce(state,'')||coalesce(city,'')||coalesce(contact_email,'')||coalesce(contact_phone,''))<=900);
grant update(business_type,industry,country,state,city,gstin,contact_email,contact_phone)
 on public.workspaces to authenticated;

create function public.open_workspace(details jsonb) returns uuid
language plpgsql security invoker set search_path='' as $$
declare target uuid;
begin
 target := public.create_workspace(details->>'name');
 update public.workspaces set business_type=details->>'business_type',industry=details->>'industry',
 country=coalesce(details->>'country','India'),state=details->>'state',city=details->>'city',
 gstin=details->>'gstin',contact_email=details->>'contact_email',contact_phone=details->>'contact_phone'
 where id=target;
 if not found then raise exception 'Workspace initialization failed'; end if;
 return target;
end $$;
revoke all on function public.open_workspace(jsonb) from public,anon;
grant execute on function public.open_workspace(jsonb) to authenticated;

-- Profiles stay private outside this membership-checked projection.
create function public.workspace_roster(target uuid)
returns table(user_id uuid,role text,active boolean,display_name text)
language sql stable security definer set search_path='' as $$
 select m.user_id,m.role,m.active,p.display_name from public.workspace_memberships m
 join public.profiles p on p.id=m.user_id
 where m.workspace_id=target and public.is_workspace_member(target)
 order by m.created_at,m.id
$$;
revoke all on function public.workspace_roster(uuid) from public,anon;
grant execute on function public.workspace_roster(uuid) to authenticated;

alter table public.cases drop constraint cases_status_check,
 add column reference text not null default ('SL-'||upper(substr(replace(gen_random_uuid()::text,'-',''),1,12))),
 add column buyer_details text, add column description text, add column transaction_type text,
 add column disputed_amount numeric(18,2), add column invoice_reference text,
 add column purchase_order_reference text, add column transaction_date date,
 add column priority text not null default 'medium' check(priority in ('low','medium','high','urgent')),
 add check(status in ('draft','open','processing','awaiting_evidence','review','resolved','archived')),
 add check(disputed_amount is null or (disputed_amount>=0 and disputed_amount<10000000000000000)),
 add check(length(trim(reference)) between 1 and 64 and reference=trim(reference)),
 add constraint case_fields_bounded check (length(trim(title)) between 1 and 180 and currency ~ '^[A-Z]{3}$'
 and length(coalesce(description,''))<=4000 and length(coalesce(buyer_details,''))<=1000
 and length(coalesce(buyer_name,''))<=180 and length(coalesce(supplier_name,''))<=180
 and length(coalesce(invoice_reference,''))<=100 and length(coalesce(purchase_order_reference,''))<=100
 and length(coalesce(transaction_type,''))<=100) not valid;
create unique index case_reference_unique on public.cases(workspace_id,lower(reference));
create index case_filter on public.cases(workspace_id,status,priority,updated_at desc);
grant insert(reference,buyer_details,description,transaction_type,disputed_amount,currency,
 invoice_reference,purchase_order_reference,transaction_date,priority,status),
 update(reference,buyer_details,description,transaction_type,disputed_amount,currency,
 invoice_reference,purchase_order_reference,transaction_date,priority) on public.cases to authenticated;

create function silora_private.guard_case() returns trigger language plpgsql set search_path='' as $$
begin
 if tg_op='INSERT' then
  if new.status not in ('draft','open','processing','awaiting_evidence','review') then
   raise exception 'Invalid initial status' using errcode='23514';
  end if;
 elsif old.status='archived' or (old.status='resolved' and
   (new.status not in ('open','archived') or (to_jsonb(new)-'status'-'updated_at')<>(to_jsonb(old)-'status'-'updated_at')))
 or (old.status='draft' and new.status not in ('draft','open','archived'))
 or (old.status<>'draft' and new.status='draft')
 or (new.status='archived' and (to_jsonb(new)-'status'-'updated_at')<>(to_jsonb(old)-'status'-'updated_at')) then
  raise exception 'Invalid case transition' using errcode='23514';
 end if;
 return new;
end $$;
revoke all on function silora_private.guard_case() from public,anon,authenticated;
create trigger case_lifecycle before insert or update on public.cases for each row execute function silora_private.guard_case();

-- Milestones are written in the transaction that changes the source row.
alter table public.timeline_events alter column case_id drop not null,
 add foreign key(workspace_id) references public.workspaces(id) on delete cascade;
create index activity_recent on public.timeline_events(workspace_id,occurred_at desc,id);
create function silora_private.record_activity() returns trigger
language plpgsql security definer set search_path='' as $$
declare tenant uuid; subject uuid; events text[]; kind text; info jsonb:='{}';
begin
 if auth.uid() is null then return null; end if;
 if tg_table_name='workspace_memberships' then
  if tg_op='DELETE' then
   tenant:=old.workspace_id; events:=array['member_removed'];
  else
   tenant:=new.workspace_id;
   events:=array[case when tg_op='INSERT' then 'member_added' else 'membership_changed' end];
   info:=jsonb_build_object('role',new.role,'active',new.active);
  end if;
 elsif tg_table_name='documents' then
  tenant:=new.workspace_id; subject:=new.case_id; events:=array['document_uploaded'];
 else
  tenant:=new.workspace_id; subject:=new.id;
  if tg_op='INSERT' then events:=array['case_created'];
  else
   events:=array[]::text[];
   if old.status<>new.status then events:=array_append(events,'status_changed'); end if;
   if old.priority<>new.priority then events:=array_append(events,'priority_changed'); end if;
   if (to_jsonb(old)-'priority'-'status'-'updated_at')<>(to_jsonb(new)-'priority'-'status'-'updated_at') then
    events:=array_append(events,'case_updated');
   end if;
   info:=jsonb_build_object('status',new.status,'priority',new.priority);
  end if;
 end if;
 foreach kind in array events loop
  insert into public.timeline_events(workspace_id,case_id,event_type,occurred_at,actor_id,payload)
   values(tenant,subject,kind,clock_timestamp(),auth.uid(),info);
 end loop;
 return null;
end $$;
revoke all on function silora_private.record_activity() from public,anon,authenticated;
create trigger case_activity after insert or update on public.cases for each row execute function silora_private.record_activity();
create trigger membership_activity after insert or update or delete on public.workspace_memberships for each row execute function silora_private.record_activity();
create trigger evidence_activity after insert on public.documents for each row execute function silora_private.record_activity();

-- Only the backend can create a private object. Bind the manifest to the object
-- path, actor and immutable metadata to prevent fabricated Data API inserts.
create unique index document_content_unique on public.documents(workspace_id,case_id,sha256) where deleted_at is null;
alter table public.documents add constraint bounded_original check(
 length(original_name) between 1 and 180 and original_name !~ '[[:cntrl:]/]' and strpos(original_name,chr(92))=0
 and size_bytes<=25000000 and length(coalesce(document_type,''))<=64) not valid;
create function silora_private.original_exists(path text) returns boolean
language sql stable security definer set search_path='' as $$
 select exists(select 1 from storage.objects o join public.cases c on c.workspace_id::text=split_part(path,'/',1) and c.id::text=split_part(path,'/',2) where public.is_workspace_member(c.workspace_id) and o.bucket_id='silora-documents' and o.name=path)
$$;
revoke all on function silora_private.original_exists(text) from public,anon;
grant execute on function silora_private.original_exists(text) to authenticated;
grant insert(id,workspace_id,case_id,object_key,original_name,media_type,size_bytes,sha256,document_type,uploaded_by)
 on public.documents to authenticated;
create policy attach_original on public.documents for insert to authenticated with check(
 uploaded_by=auth.uid() and silora_private.my_role(workspace_id) in ('owner','admin','member')
 and exists(select 1 from public.cases c where c.workspace_id=documents.workspace_id and c.id=documents.case_id
 and c.status not in ('archived','resolved'))
 and object_key=workspace_id::text||'/'||case_id::text||'/'||substr(encode(sha256(convert_to(
 id::text||uploaded_by::text||sha256::text||size_bytes::text||media_type||original_name,'UTF8')),'hex'),1,32)
 and silora_private.original_exists(object_key)
);
create function public.case_metrics(target uuid) returns jsonb
language sql stable security invoker set search_path='' as $$
 with scoped as (select status,priority,currency,disputed_amount from public.cases where workspace_id=target),
 active as (select * from scoped where status not in ('resolved','archived','draft'))
 select jsonb_build_object(
 'active',(select count(*) from active),
 'statuses',coalesce((select jsonb_object_agg(status,n) from (select status,count(*) n from scoped group by status) s),'{}'),
 'priorities',coalesce((select jsonb_object_agg(priority,n) from (select priority,count(*) n from active group by priority) p),'{}'),
 'amounts',coalesce((select jsonb_object_agg(currency,total::text) from (select currency,sum(disputed_amount) total from active where disputed_amount is not null group by currency) a),'{}'))
$$;
revoke all on function public.case_metrics(uuid) from public,anon;
grant execute on function public.case_metrics(uuid) to authenticated;
