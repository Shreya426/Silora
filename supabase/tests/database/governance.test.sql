begin;
create extension if not exists pgtap with schema extensions;
select plan(50);
insert into auth.users(id) select ('10000000-0000-4000-8000-00000000000'||i)::uuid from generate_series(1,5) i;
insert into public.workspaces(id,name,created_by) values ('10000000-0000-4000-8000-000000000001','Synthetic Stationery','10000000-0000-4000-8000-000000000001'),('10000000-0000-4000-8000-000000000002','Synthetic Freight','10000000-0000-4000-8000-000000000002');
insert into public.workspace_memberships(workspace_id,user_id,role) values
 ('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001','owner'),('10000000-0000-4000-8000-000000000002','10000000-0000-4000-8000-000000000002','owner'),('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000003','reviewer'),('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000004','member');
insert into public.cases(id,workspace_id,title,created_by) values ('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001','April invoice','10000000-0000-4000-8000-000000000001'),('10000000-0000-4000-8000-000000000002','10000000-0000-4000-8000-000000000002','Delivery','10000000-0000-4000-8000-000000000002');
insert into public.documents(id,workspace_id,case_id,object_key,original_name,media_type,size_bytes,sha256,uploaded_by)
 values ('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001/10000000-0000-4000-8000-000000000001/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa','sample.pdf','application/pdf',4096,repeat('b',64),'10000000-0000-4000-8000-000000000001');
set local role authenticated;
set local request.jwt.claim.sub='10000000-0000-4000-8000-000000000001';
select is(jsonb_array_length(public.dashboard_overview(auth.uid())->'recent_cases'),1,'one authorized case');
select is(jsonb_array_length(public.dashboard_overview('10000000-0000-4000-8000-000000000002')->'recent_cases'),0,'dashboard uses caller RLS');
select is(public.audit_evidence_access(auth.uid(),auth.uid(),null)::int,1,'authorized access recorded');
select throws_ok($$select public.audit_evidence_access(auth.uid(),gen_random_uuid(),null)$$,'42501',null,'foreign document denied');
select throws_ok($$select * from silora_private.governance_events$$,'42501',null,'no direct access');
reset role;
select throws_ok($$delete from silora_private.governance_events$$,'23514',null,'immutable access record');
set local role authenticated;
select public.enqueue_document(auth.uid(),auth.uid(),gen_random_uuid(),'local-v1');
reset role;
select id from silora_private.claim_document_job(auth.uid(),120);
select silora_private.publish_document_extraction((select id from public.document_processing_jobs),auth.uid(),1,'completed',1,
'{"category":"invoice","decision":"known","confidence_reason":"none"}',
'[{"fact_type":"invoice.seller","raw_value":"Test","source_locator":{"kind":"page","page":1},"extraction_method":"text","confidence_reason":"none"},
{"fact_type":"invoice.buyer","raw_value":"TEST","source_locator":{"kind":"page","page":1},"extraction_method":"text","confidence_reason":"none"}]','{}','[]');
select set_config('test.e',(select id::text from public.document_extractions),true);
insert into silora_private.governance_reports select id,workspace_id,document_id,'{"status":"ready","policy":"local-1","mode":"mask","pages":[],"canonical":[{"value":"private fixture"}],"entities":[],"duplicates":[]}'::jsonb,now() from public.document_extractions;
insert into silora_private.entity_observations(workspace_id,document_id,extraction_id,fact_id,kind,display,alias,identifier)
 select workspace_id,document_id,extraction_id,id,'party',raw_value#>>'{}','test',fact_type from public.extracted_facts;
select set_config('test.left',(select id::text from silora_private.entity_observations order by id limit 1),true);
select set_config('test.right',(select id::text from silora_private.entity_observations order by id desc limit 1),true);
select is((silora_private.entity_pairs(auth.uid(),current_setting('test.e')::uuid)->0->>'reason'='conflict')::int,1,'same alias different identifiers');
create function pg_temp.decide() returns int language sql as $$
select public.resolve_entity_pair('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001',current_setting('test.e')::uuid,current_setting('test.left')::uuid,current_setting('test.right')::uuid,0,'distinct')
$$;
set local role authenticated;
select is((public.read_governance(auth.uid(),auth.uid(),current_setting('test.e')::uuid,false) ? 'canonical')::int,0,'preview excludes restricted values');
select is((public.read_governance(auth.uid(),auth.uid(),current_setting('test.e')::uuid,true) ? 'canonical')::int,1,'reviewer reads restricted fields');
select throws_ok($$select * from silora_private.governance_reports$$,'42501',null,'direct reads denied');
select throws_ok($$select public.resolve_entity_pair('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001',current_setting('test.e')::uuid,current_setting('test.left')::uuid,current_setting('test.right')::uuid,0,'same')$$,'PT409',null,'conflicting identity denied');
select is(pg_temp.decide(),1,'manual resolution');
select throws_ok($$select pg_temp.decide()$$,'PT409',null,'stale revision denied');
set local request.jwt.claim.sub='10000000-0000-4000-8000-000000000002';
select throws_ok($$select pg_temp.decide()$$,'42501',null,'other tenant denied');
select throws_ok($$select public.read_governance('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001',current_setting('test.e')::uuid,false)$$,'42501',null,'other tenant cannot access preview');
set local request.jwt.claim.sub='10000000-0000-4000-8000-000000000004';
select throws_ok($$select pg_temp.decide()$$,'42501',null,'member denied');
select throws_ok($$select public.read_governance('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001',current_setting('test.e')::uuid,true)$$,'42501',null,'member cannot access canonical values');
reset role;
select throws_ok($$delete from silora_private.entity_decisions$$,'23514',null,'immutable decisions');
select is((select count(*)::int from silora_private.governance_events where event='governance_read'),2,'authorized reads audited');
set local request.jwt.claim.sub='10000000-0000-4000-8000-000000000001';
set local role authenticated;
select throws_ok($$select * from silora_private.case_reconciliations$$,'42501',null,'no client ledger');
select throws_ok($$select public.append_reconciliation(auth.uid(),auth.uid(),auth.uid(),'{}','{}')$$,'42501',null,'no direct money writes');
select throws_ok($$select public.reconciliation_state(auth.uid(),gen_random_uuid())$$,'42501',null,'wrong case');
select set_config('test.digest',public.reconciliation_state(auth.uid(),auth.uid())->>'digest',true);
select set_config('test.command',jsonb_build_object('version',0,'request_id',gen_random_uuid(),'digest',current_setting('test.digest'),'action','start')::text,true);
reset role;
create function pg_temp.commit_review() returns integer language sql as $$
 select public.append_reconciliation('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001',current_setting('test.command')::jsonb,'{"decisions":{}}')
$$;
set local role service_role;
select is(pg_temp.commit_review(),1,'trusted writer');
select is(pg_temp.commit_review(),1,'idempotent request');
select set_config('test.command',(current_setting('test.command')::jsonb||jsonb_build_object('request_id',gen_random_uuid()))::text,true);
select throws_ok($$select pg_temp.commit_review()$$,'PT409',null,'stale version');
reset role;
select throws_ok($$delete from silora_private.case_reconciliations$$,'23514',null,'immutable ledger');
set local role authenticated;
set local request.jwt.claim.sub='10000000-0000-4000-8000-000000000002';
select throws_ok($$select public.reconciliation_state('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001')$$,'42501',null,'foreign reviewer denied');
set local request.jwt.claim.sub='10000000-0000-4000-8000-000000000004';
select throws_ok($$select public.reconciliation_state('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001')$$,'42501',null,'non reviewer denied');
select throws_ok($$select public.intelligence_state('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001')$$,'42501',null,'no member analysis');
set local request.jwt.claim.sub='10000000-0000-4000-8000-000000000001';
select throws_ok($$select * from silora_private.analysis_runs$$,'42501',null,'no direct run reads');
select throws_ok($$select public.save_intelligence(auth.uid(),auth.uid(),auth.uid(),1,'','{}')$$,'42501',null,'no client publishing');
reset role;
create function pg_temp.run_analysis() returns uuid language sql as $$
select public.save_intelligence('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001',1,current_setting('test.digest'),'{"window":{},"findings":[{"category":"network","id":"example"}]}')
$$;
set local role service_role;
select set_config('test.run',pg_temp.run_analysis()::text,true);
select is((pg_temp.run_analysis()=current_setting('test.run')::uuid)::int,1,'same run');
reset role;
set local role authenticated;
select is(jsonb_array_length(public.intelligence_state(auth.uid(),auth.uid())->'runs'),1,'one run');
select throws_ok($$select * from silora_private.investigation_turns$$,'42501',null,'no direct turns');
select throws_ok($$select public.append_investigation(auth.uid(),auth.uid(),auth.uid(),1,'',0,'{}','{}')$$,'42501',null,'no fabricated answers');
reset role;
create function pg_temp.add_turn() returns int language sql as $$
select public.append_investigation(auth.uid(),auth.uid(),auth.uid(),1,current_setting('test.digest'),0,jsonb_build_object('session',auth.uid(),'run',current_setting('test.run'),'expected',0,'objective','Synthetic'),'{"status":"answered"}')
$$;
select is(pg_temp.add_turn(),1,'save first turn');
select throws_ok($$select pg_temp.add_turn()$$,'PT409',null,'lost update blocked');
select throws_ok($$delete from silora_private.investigation_turns$$,'23514',null,'immutable turn');
set local role authenticated;
select is((public.investigation_history(auth.uid(),auth.uid(),auth.uid())->0->>'stale')::boolean::int,0,'resume');

select is(jsonb_array_length(public.intelligence_state(auth.uid(),auth.uid(),current_setting('test.run')::uuid,'{"finding":"example","action":"observed","expected":0,"note":""}')->'decisions'),1,'one decision');
select throws_ok($$select public.intelligence_state(auth.uid(),auth.uid(),current_setting('test.run')::uuid,'{"finding":"example","action":"dismissed","expected":0,"note":""}')$$,'PT409',null,'stale review');
select throws_ok($$select public.intelligence_state(auth.uid(),auth.uid(),current_setting('test.run')::uuid,'{"finding":"fake","action":"dismissed","expected":0,"note":""}')$$,'42501',null,'wrong finding');
set local request.jwt.claim.sub='10000000-0000-4000-8000-000000000002';
select throws_ok($$select public.intelligence_state(auth.uid(),auth.uid(),current_setting('test.run')::uuid)$$,'42501',null,'other tenant run');
select throws_ok($$select public.investigation_history('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001')$$,'42501',null,'other tenant history');
reset role;
select throws_ok($$delete from silora_private.finding_reviews$$,'23514',null,'immutable review');
select throws_ok($$delete from silora_private.analysis_runs$$,'23514',null,'immutable run');
select set_config('test.command',(current_setting('test.command')::jsonb||jsonb_build_object('version',1,'request_id',gen_random_uuid()))::text,true);
select is(pg_temp.commit_review(),2,'advance case version');
set local role authenticated;
set local request.jwt.claim.sub='10000000-0000-4000-8000-000000000001';
select throws_ok($$select public.intelligence_state(auth.uid(),auth.uid(),current_setting('test.run')::uuid)$$,'PT409',null,'stale run read');
select throws_ok($$select public.intelligence_state(auth.uid(),auth.uid(),current_setting('test.run')::uuid,'{"finding":"example","action":"observed","expected":1,"note":""}')$$,'PT409',null,'stale run decision');
select is((public.investigation_history(auth.uid(),auth.uid(),auth.uid())->0->>'stale')::boolean::int,1,'stale history');
select * from finish();
rollback;
