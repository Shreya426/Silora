# Silora product experience redesign

## Workspace and navigation

The previous login path selected the first business membership even when it held no cases. Accounts without memberships went to onboarding. The populated ledger required a separate manual selection. Removing the login link did not change that logic.

Email and Google sign-in now open the same authenticated dashboard. The backend asks PostgREST for the active user's memberships with at most one visible case ID per business under the user's RLS policies. The workspace listing exposes a presence flag. A case is the threshold because evidence and reconciliation belong to cases. The saved business wins if populated, otherwise the first populated business in membership order wins. If none has cases, the application selects **Sahya Industrial Supplies**. An explicit business selection still opens an empty business. No membership is required to view Sahya, and creating a business remains a separate action. The profile menu supports logout in both modes.

### Provisioning and isolation

Sahya is a read-only virtual workspace. Every verified account has the same non-transferable right to read the fixed edition. The authenticated FastAPI route `GET /api/v1/workspaces/sahya` verifies the bearer token, builds the edition through the Python allocation engine and returns private, non-cacheable JSON. The server caches immutable bytes per process. Simultaneous first requests may compute the same bytes twice but create no database records. A restart reconstructs the same edition. No schema migration, seeded tenant, per-account copy or service-role write is required.

The identifier `sahya` cannot be used as a UUID in private tenant mutation routes. Private data remains behind membership and RLS checks. The old exploration URL redirects to the protected dashboard. The assistant verifies the server session and retrieves the same FastAPI edition using the user's token. The generated JSON file is used for test parity and type definitions only. No private records are merged into the reference ledger.

### Edition and consistency

Six invoice reviews across five buyers reference 16 records. These include six invoices, seven payments, one return, one credit note and one debit note. The graph has 22 nodes and 22 links. Each review cites its source IDs. Document details show the source locator, direction, field checks and privacy notes. Review narratives, provenance labels and privacy notes are part of the authored edition. They are not outputs from processing uploaded PDFs or running a privacy scanner.

The six invoices total ₹16,90,000. Confirmed receipts total ₹12,50,000. Returns add ₹65,000 and net adjustments subtract ₹15,000, leaving ₹4,90,000. Two invoices are settled. The ₹2,45,000 disputed exposure is the open balance of the two high-priority reviews with a reversal or an unconfirmed transfer. CAN-241-4 is excluded from receipts. Tests compare every invoice to its confirmed records, resolve the graph and review references, and check stable results under concurrent reads.

Workspace navigation groups overview, cases and documents alongside financial analysis, graph, investigations and reports. The private dashboard retains case-management metrics and first-case guidance. Use **Financial overview** with a current case reconciliation to open the shared financial desk. The private overview is per case. It does not aggregate all private ledgers into a business-wide balance.

Sahya uses a fixed read-only book generated from the allocation engine and a confirmed relationship graph. Its query endpoint accepts bounded questions and selectors. Private requests use the authenticated FastAPI workspace and case routes. No Sahya rows are inserted into customer tables. The financial desk shares rendering for exposure, payment activity, counterparties, registers, review and report previews. Case editing, uploads, saved notebooks and financial writes remain private workflows. The reference book does not exercise those services.

## Following an amount

1. Open the exposure chart and choose Kaveri Pumps, INV-241. Two confirmed payments total ₹2,80,000. The ₹20,000 credit brings the ₹4,80,000 invoice to ₹1,80,000 outstanding. CAN-241-4 is a separate unconfirmed transfer. The balance excludes it.
2. Filter exposure by settlement state. The payment activity chart filters dated confirmed allocations and returns independently. Select a bar to inspect its source. The queue links unresolved items, reversals and missing payments to review. Counterparties show invoice exposure and payment history within the selected book.
3. Search and sort the register, inspect the source and matching basis, and follow related records. Private rows retain document, version, revision and row identity. Candidate rows represent comparisons and cannot be summed as cash receipts. The server projects decimal balances and groups candidates by invoice. An outdated ledger requires a refresh.
4. Inspect the shared graph renderer, linked records and confirmed path between two Kaveri payments. Private analysis uses saved graph runs. Current-run checks prevent the assistant from relying on outdated analysis. The exception list is a review aid. It makes no finding of misconduct.
5. Review the balance breakdown and evidence before downloading a text report. Private case tools also lead to the existing reconciliation, notebook and report workflows.

## Assistant and permissions

The workspace shell lazy-loads Silora AI. Outside a private case, search for a case before querying its evidence. Within a case the panel accepts selected invoice, comparison, graph and notebook context. Minimize, expand, copy, stop or retry. Recent turns are bounded to 30 and kept in memory. Durable investigation history remains in the notebook. Changing scope or reloading may discard conversation state.

Private queries retrieve the authorized ledger and use local intent routing, the investigation workflow, evidence retrieval and claim validation. The provider receives no customer questions or records. The read-only Sahya adapter uses deterministic responses from the fixed book. Both stream newline-delimited JSON status, text and structured results. These are application events, not model tokens. Results can contain breakdowns, citations, suggested navigation and an approval preview. Unsupported questions and insufficient evidence can return no conclusion.

An eligible single INR payment can be proposed against the current invoice. The backend calculates the amount, binds the command to user, workspace, case, target, digest and version, and issues a single-use five-minute handle. Review and confirm are separate controls. A text reply cannot approve. The decision endpoint rechecks reviewer access and case status. The existing reconciliation service checks ledger state and records the decision. The panel verifies the returned version and refreshes ledger consumers. Cancellation consumes the handle without writing a decision. Pending handles are process-local and fail closed on restart or worker mismatch. Multi-worker routing or shared durable storage remains deployment work.

A case request opens an editable invoice-linked draft through the standard case form. The user must submit it. Rejections, corrections, dispute resolution and other changes remain in their existing authorized screens. The assistant has no generic mutation, evidence deletion or audit-editing tool. No new retention or consent policy was introduced.

## Signed-in verification

The final local integrated run passed all 21 Edge tests in 5.1 minutes. An earlier parallel run timed out on a Google callback. It passed on the full standalone rerun without changing that expectation. Temporary PostgreSQL and the local FastAPI server served the integrated workflow. The account fixture substituted for Supabase Auth, membership listings and selected business endpoints. The browser requested the actual FastAPI Sahya route. It did not use production credentials.

| Scenario | Result |
| --- | --- |
| Registration and first sign-in | Email registration and login reached the populated dashboard before explicitly switching to an empty business. |
| Existing account with no cases | The dashboard selected Sahya. The business switch preserved the empty state and case creation flow. |
| No memberships | Google sign-in reached the populated dashboard and explicit setup opened a blank business form. |
| Existing business with records | A separate account retained its private invoice at login. Switching to Sahya removed that invoice from the view. |
| Returning account | Logout and login produced one Sahya option and six invoices. |
| Isolation | Independent browser contexts had distinct workspace options. Anonymous exploration redirected to login. Anonymous questions failed. FastAPI tests separately checked two verified identities, denied anonymous reads and rejected writes. |

The browser tests covered cases, documents, transactions, reconciliation, counterparties, exceptions, graph, investigations, report export, citations, retry, date filters and read-only behavior. They also exercised the private extraction and allocation workflows. The pipeline confirmed the correlated error record for a rejected over-allocation. The actual hosted PostgREST embedded membership query and live tenant policies remain unverified.

The focused Python suite passed 60 tests. The frontend suite passed 14 tests. TypeScript, ESLint, Prettier, Ruff and mypy passed. The local PostgreSQL checks covered migration compatibility, concurrent job deduplication, competing reviews and projection ownership.

## Local observations

These single development runs include the login redirect and workspace loading. They are not production latency estimates.

| Width | Sign-in to populated dashboard | Graph navigation |
| --- | ---: | ---: |
| 1440 | 1821 ms | 788 ms |
| 1024 | 2542 ms | 867 ms |
| 768 | 1995 ms | 766 ms |
| 390 | 1832 ms | 652 ms |

An authenticated assistant retry returned headers at 139 ms and rendered the cited answer at 162 ms. Large-document, throttled-network and tail-latency measurements remain separate work.

## Browser captures

[Entry](../ui/entry-1440.png) · [Private workspace](../ui/workspace.png) · [Desktop overview](../ui/overview-1440.png) · [Tablet overview](../ui/overview-768.png) · [Mobile overview](../ui/overview-390.png) · [Review](../ui/review-1440.png) · [Graph](../ui/graph-1440.png) · [Desktop assistant](../ui/assistant-1440.png) · [Mobile assistant](../ui/assistant-390.png)

The first desktop capture scrolled past the start of long answers. Responses now anchor at the latest question. The tablet journey also exposed a stale invoice selection during rapid navigation. Same-route changes now update the selected view directly, and the test checks the exact invoice.

## Deployment boundary

Hosted Supabase, real Google sign-in, deployed RLS, provider calls, multi-worker approvals and production performance were not verified. No hosted migrations were applied. No live Groq reasoning over customer data is claimed.
