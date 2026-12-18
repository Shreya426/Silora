# Data model

Every tenant-owned row includes `workspace_id`. Composite foreign keys keep related rows within one workspace. RLS is enabled on all tenant tables. The executable proposal is `supabase/migrations/0001_initial.sql`.

`extracted_facts` records source document, JSON locator (page, table, row, cell, or span), extraction method/version, confidence, raw and normalized values, review status, reviewer, and timestamps. `evidence_links` connects facts and discrepancies to source documents and locators. `fact_review_events` retains correction history.

Tables: workspaces, workspace_members, cases, documents, transactions, extracted_facts, discrepancies, evidence_links, timeline_events, investigation_reports, fact_review_events. Private document content lives in Storage; PostgreSQL stores opaque object keys and checksums.
