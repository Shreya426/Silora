-- Qualify the outer key. Bare name inside the subquery binds to workspaces.name.
alter policy silora_list on storage.objects using (
 bucket_id in ('silora-documents','silora-artifacts','silora-reports')
 and silora_private.visible_object(storage.objects.name)
 and (storage.allow_only_operation('object.list') or (
   bucket_id='silora-artifacts' and storage.allow_only_operation('object.delete_many')
   and exists (select 1 from public.workspaces w
     where w.id::text=split_part(storage.objects.name,'/',1) and public.is_workspace_admin(w.id))
 ))
);
alter policy retire_artifact on storage.objects using (
 bucket_id='silora-artifacts' and storage.allow_only_operation('object.delete_many')
 and silora_private.visible_object(storage.objects.name)
 and exists (select 1 from public.workspaces w
   where w.id::text=split_part(storage.objects.name,'/',1) and public.is_workspace_admin(w.id))
);
