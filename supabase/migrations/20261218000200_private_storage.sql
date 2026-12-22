insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types) values
 ('silora-artifacts','silora-artifacts',false,25000000,array['application/json','image/png','application/pdf']),
 ('silora-reports','silora-reports',false,25000000,array['application/pdf']);
drop policy silora_object_read on storage.objects;
drop policy silora_object_insert on storage.objects;
drop policy silora_object_delete on storage.objects;

-- Invalid names fail closed without casting attacker-controlled strings to UUID.
create function silora_private.visible_object(path text) returns boolean
language sql stable security invoker set search_path='' as $$
 select path ~ '^[0-9a-f-]{36}/[0-9a-f-]{36}/[0-9a-f]{32}$'
 and exists(select 1 from public.cases c where c.workspace_id::text=split_part(path,'/',1)
 and c.id::text=split_part(path,'/',2))
$$;
revoke all on function silora_private.visible_object(text) from public,anon;
grant execute on function silora_private.visible_object(text) to authenticated;
-- Restrict SELECT to metadata listing and authorized artifact removal. No client signing.
create policy silora_list on storage.objects for select to authenticated using(
 bucket_id in ('silora-documents','silora-artifacts','silora-reports')
 and silora_private.visible_object(name)
 and (storage.allow_only_operation('object.list') or
 (bucket_id='silora-artifacts' and storage.allow_only_operation('object.delete_many')
 and exists(select 1 from public.workspaces w where w.id::text=split_part(name,'/',1) and public.is_workspace_admin(w.id))))
);
create policy retire_artifact on storage.objects for delete to authenticated using(
 bucket_id='silora-artifacts' and storage.allow_only_operation('object.delete_many')
 and silora_private.visible_object(name)
 and exists(select 1 from public.workspaces w where w.id::text=split_part(name,'/',1) and public.is_workspace_admin(w.id))
);
-- No client INSERT/UPDATE. Regeneration will use a new immutable key.
