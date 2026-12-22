begin;
create extension if not exists pgtap with schema extensions;
select plan(33);
select is((select count(*)::int from pg_class where relnamespace='public'::regnamespace and relrowsecurity
 and relname in ('profiles','workspaces','workspace_memberships','cases','documents','transactions','extracted_facts','discrepancies','evidence_links','timeline_events','investigation_reports','review_history')),12,'RLS coverage');
select is((select count(*)::int from storage.buckets where id in ('silora-documents','silora-artifacts','silora-reports') and not public),3,'private buckets');

insert into auth.users(id) select ('00000000-0000-4000-8000-00000000000'||i)::uuid from generate_series(1,5) i;
insert into public.workspaces(id,name,created_by) select id,'Synthetic',id from auth.users where id in
 ('00000000-0000-4000-8000-000000000001','00000000-0000-4000-8000-000000000002');
insert into public.workspace_memberships(workspace_id,user_id,role)
 select id,id,'owner' from public.workspaces where name='Synthetic' and id=created_by;
insert into public.cases(id,workspace_id,title,created_by)
 select id,id,'Fixture',created_by from public.workspaces where name='Synthetic' and id=created_by;
insert into storage.objects(bucket_id,name) select 'silora-documents',id||'/'||id||'/'||repeat('a',32) from public.cases where title='Fixture' and id=workspace_id;

insert into public.documents(id,workspace_id,case_id,object_key,original_name,media_type,size_bytes,sha256,uploaded_by)
 select id,id,id,id||'/'||id||'/'||repeat('a',32),'fixture.pdf','application/pdf',1,repeat('b',64),id
 from public.cases where id='00000000-0000-4000-8000-000000000001';
insert into public.extracted_facts(id,workspace_id,case_id,document_id,fact_type,raw_value,source_locator,extraction_method,extractor_version,confidence)
 select id,id,id,id,'fixture','1','{"page":1}','synthetic','1',1 from public.documents where id='00000000-0000-4000-8000-000000000001';
insert into public.cases(id,workspace_id,title,created_by)
 select '00000000-0000-4000-8000-000000000006',id,'Second case',id from public.documents where id='00000000-0000-4000-8000-000000000001';
select throws_ok($$insert into public.evidence_links(workspace_id,case_id,fact_id,relation)
 values('00000000-0000-4000-8000-000000000001','00000000-0000-4000-8000-000000000006','00000000-0000-4000-8000-000000000001','supports')$$,'23503',null,'same-tenant cross-case substitution rejected');
insert into storage.objects(bucket_id,name)
 select 'silora-artifacts',name from storage.objects where bucket_id='silora-documents' and name like '00000000-0000-4000-8000-00000000000%';
set local role authenticated;
set local request.jwt.claim.sub='00000000-0000-4000-8000-000000000001';
select is((select count(*)::int from public.workspaces),1,'owner sees one workspace');
select is((select count(*)::int from public.profiles),1,'own profile only');
select throws_ok($$insert into public.cases(workspace_id,title,created_by) values('00000000-0000-4000-8000-000000000002','Denied',auth.uid())$$,'42501',null,'cross tenant insert denied');
select throws_ok($$insert into public.workspace_memberships(workspace_id,user_id,role) values('00000000-0000-4000-8000-000000000002',auth.uid(),'admin')$$,'42501',null,'cannot join foreign workspace');
insert into public.workspace_memberships(workspace_id,user_id,role) values
 (auth.uid(),'00000000-0000-4000-8000-000000000003','admin'),
 (auth.uid(),'00000000-0000-4000-8000-000000000004','reviewer'),
 (auth.uid(),'00000000-0000-4000-8000-000000000005','member');
select is((select count(*)::int from public.workspace_memberships),4,'owner manages memberships');
set local storage.operation='storage.object.list';
select is((select count(*)::int from storage.objects where bucket_id='silora-documents'),1,'only own case object listed');
set local storage.operation='storage.object.sign';
select is((select count(*)::int from storage.objects where bucket_id='silora-documents'),0,'direct signing denied');
set local request.jwt.claim.sub='00000000-0000-4000-8000-000000000003';
set local storage.operation='storage.object.delete_many';
with removed as (delete from storage.objects where bucket_id='silora-artifacts' returning name)
 select is(count(*)::int,1,'admin removes only own artifact') from removed;
select is((select count(*)::int from public.workspace_roster('00000000-0000-4000-8000-000000000002')),0,'foreign roster hidden');
update public.cases set status='review',disputed_amount=123.45,priority='urgent' where id='00000000-0000-4000-8000-000000000001';
select is((public.case_metrics('00000000-0000-4000-8000-000000000001')->'statuses'->>'review')::int,1,'review count');
select is(((public.case_metrics('00000000-0000-4000-8000-000000000001')->'amounts'->>'INR')::numeric*100)::int,12345,'exact money');
select is((select count(*)::int from public.timeline_events where event_type in ('status_changed','priority_changed')),2,'transactional case activity');
select throws_ok($$update public.cases set status='draft' where status='review'$$,'23514',null,'cannot regress to draft');
update public.cases set status='resolved' where status='review';
update public.cases set status='open' where status='resolved';
select is((select count(*)::int from public.cases where status='open'),2,'admin reopens');
update public.cases set status='archived' where id='00000000-0000-4000-8000-000000000006';
select throws_ok($$update public.cases set title='Blocked' where status='archived'$$,'23514',null,'archived case immutable');
select throws_ok('delete from public.timeline_events','42501',null,'history protected');
with changed as (update public.workspaces set name='Renamed' returning id) select is(count(*)::int,1,'admin can rename own workspace only') from changed;
with changed as (delete from public.workspace_memberships where role='owner' returning id) select is(count(*)::int,0,'owner protected') from changed;
select throws_ok($$update public.workspace_memberships set role='admin' where role='member'$$,'42501',null,'admin cannot promote peers');
set local request.jwt.claim.sub='00000000-0000-4000-8000-000000000004';
insert into public.review_history(workspace_id,fact_id,reviewer_id,action,new_value)
 select workspace_id,id,auth.uid(),'corrected','2' from public.extracted_facts;
select is((select count(*)::int from public.review_history where reviewer_id=auth.uid()),1,'reviewer appends correction');
select is((select count(*)::int from public.extracted_facts where raw_value='1'),1,'original retained');
select throws_ok($$insert into public.cases(workspace_id,title,created_by) values('00000000-0000-4000-8000-000000000001','Denied',auth.uid())$$,'42501',null,'reviewer cannot author cases');
set local request.jwt.claim.sub='00000000-0000-4000-8000-000000000005';
select throws_ok($$insert into public.review_history(workspace_id,fact_id,reviewer_id,action)
 select workspace_id,id,auth.uid(),'accepted' from public.extracted_facts$$,'42501',null,'member cannot review');
insert into public.cases(workspace_id,title,created_by) values('00000000-0000-4000-8000-000000000001','Member case',auth.uid());
select is((select count(*)::int from public.cases where created_by=auth.uid()),1,'member can contribute');
with changed as (update public.cases set title='Denied' returning id) select is(count(*)::int,0,'member cannot change cases') from changed;
select throws_ok('delete from public.cases','42501',null,'destructive cascade denied');
set local request.jwt.claim.sub='00000000-0000-4000-8000-000000000003';
update public.workspace_memberships set active=false where role='member';
set local request.jwt.claim.sub='00000000-0000-4000-8000-000000000005';
select is((select count(*)::int from public.cases),0,'inactive membership denied');
do $$ begin perform public.create_workspace('Independent'); end $$;
select is((select count(*)::int from public.workspace_memberships where user_id=auth.uid() and role='owner'),1,'atomic bootstrap creates an owner');
do $$ begin perform public.open_workspace('{"name":"Example","city":"Pune"}'); end $$;
select is((select count(*)::int from public.workspaces where city='Pune'),1,'atomic business onboarding');
select is((select count(*)::int from public.workspace_memberships where user_id=auth.uid() and role='owner'),2,'multiple workspace memberships');
reset role;
select * from finish();
rollback;
