# Silora interface and workflow review

20 December 2026 · Local browser verification

## What changed

| Area | Experience | Source and safeguards |
| --- | --- | --- |
| Entry, login and registration | Split introduction with an invoice-to-bank illustration, responsive layout, password reveal, pending buttons, Google branding and account switching. The public health link and Next.js indicator were removed. | Existing SSR actions and callback. Provider availability streams separately so the email form can render while settings load. No new recovery endpoint. |
| Navigation and onboarding | Collapsible desktop sidebar, mobile drawer, current case-tool highlighting, workspace selector, profile, settings and a first-case checklist. | Existing role checks and membership verification. Workspace selection remains account-specific. |
| Live dashboard | Personal greeting, retrieval time, all-date KPIs, summary export, review queue, status and priority distributions, recent cases and activity. | Dashboard API. Active disputed amount stays per currency. Review queue selects urgent, high-priority and awaiting-evidence cases from the recent five. It is not an exhaustive risk screen. Counts have no historical comparison because the endpoint supplies a current snapshot. |
| Cases and documents | Section links, party and amount hierarchy, searchable inventory, processing states and access to reviewed fields, original files, privacy and normalization. | Existing case and document endpoints. Search applies to the current file page and available processing summaries. Original evidence remains unchanged. |
| Reconciliation | Summary counts, outstanding amounts by currency, review state styling, contextual instructions for records, comparisons, findings and version history. | Existing settlement service and versioned reviewer commands. Suggested matches remain outside confirmed allocations. |
| Graph | Node and link counts, connected components, separate candidate counts, keyboard-accessible edges, responsive labels, local focus, light and dark canvas, PNG export. | Existing analysis results and source references. Neighbour membership uses a set instead of scanning every edge for each visible node. |
| Investigations and reports | Visual separation of evidence, interpretation and gaps. Report preview includes a citation review reminder. | Existing private notebook, validated claims, citations and report export. No new external inference or permissions. |

## Read-only fictional case study

Open /explore from the public entry or sidebar. The fictional business has its own static resource bundled with this route. No account, shared credential, tenant ID, upload, storage object, database write or model call is required. A persistent header, the report content and exported graph identify the context. Selection and filtering are local to the open page. Leaving the page discards that state.

The Python builder in services/api/tests/build_case_study.py uses the settlement allocator and NetworkX to publish six invoices and sixteen records in total. The graph has 22 nodes, 21 confirmed edges and one candidate. A confirmed path connects two separate payments through their invoices and the same buyer. Select a graph link to see the supporting entries. The document register contains authored record details without claims of OCR, confidence scores or uploaded originals. Findings are written case explanations, not live model responses.

For 1–14 December, ₹16,90,000 invoiced less ₹12,50,000 confirmed payments plus ₹65,000 returned and a net adjustment of −₹15,000 leaves ₹4,90,000 outstanding. INV-241 has two instalments and a credit note. Its ₹1,80,000 open balance equals an unreferenced transfer. The transfer remains a candidate. The exposure filter changes the displayed invoices only. Portfolio KPIs keep their full-period scope.

## Design and delivery

The shared product stylesheet defines navy text, neutral surfaces, teal actions, blue analytical marks, amber review cues, violet interpretations, red exceptions, radii, spacing, elevation, content width and reduced motion. The entry illustration uses SVG and existing Lucide icons. Shared password and submit controls, portfolio, register, case review, graph and evidence links keep interaction logic separate. Only the graph canvas supports theme switching. No dependencies or migrations were added.

## Browser captures

[Entry](../ui/entry-1440.png) · [Overview](../ui/overview-1440.png) · [Review](../ui/review-1440.png) · [Graph](../ui/graph-1440.png) · [Laptop](../ui/overview-1024.png) · [Tablet](../ui/overview-768.png) · [Phone](../ui/overview-390.png)

## Measurement method and limits

The local Edge tests use Next.js development mode on loopback. Entry timings measure navigation through the first visible heading. First contentful paint comes from browser performance entries. These include development server compilation and do not establish a production performance target. Auth and Storage use local test services. A browser request guard checks the public case study for API traffic while the provider setting on the entry screen is read on the server.

| Repeat navigation | Earlier elapsed / first paint | First redesigned pass / first paint | Final pass / first paint |
| --- | --- | --- | --- |
| Home | 581 / 352 ms | 682 / 412 ms | 404 / 260 ms |
| Login | 566 / 288 ms | 934 / 576 ms | 618 / 392 ms |

These individual samples show a slower repeat entry in that run. The home route previously rendered a static introduction and now exposes a working login form. The first redesigned home navigation in this run took 1,436 ms with first paint at 608 ms. The first login navigation took 858 ms. The old first-load measurement was not retained. Do not infer a speedup from these numbers.

Initial case-study navigation in the four-width pass took 427–1,061 ms. Opening the deferred graph took 515–858 ms through visible SVG. These new routes have no previous counterpart. The public page has no customer data fetch. The authenticated overview still fetches workspace membership and its dashboard snapshot. Route-specific record queries are deferred until opened. Rendering uses native meters and SVG. No user-session caching or authorization change was introduced. The largest observed development scripts were React DOM at roughly 1.05 MB and Next development tools at roughly 0.93 MB decoded. Disabling the indicator does not remove the development runtime.

## Regression coverage

The entry test measures navigation. The home test checks branding, account creation, the case-study link, absence of public health navigation and direct API health during the native run. The auth suite covers registration, Google callback and failures, session restoration, authorization, workspace export, sidebar controls, settings, review conflicts, allocation persistence and source retrieval. The case-study suite covers 1440, 1024, 768 and 390 pixel widths, component interaction, case and document filtering, report download, graph navigation, browser errors and horizontal overflow. Captures use local records. [Signed-in first-use workspace](../ui/workspace.png) masks identifying headings.

The Python publication test compares the committed JSON content with a fresh calculation and checks totals, reversal effects, allowed evidence links and exclusion of the candidate. UI verification does not constitute a live OAuth exchange, hosted RLS verification, a third-party security review, field performance data or an accessibility certification. No verified historical time series is available on the live dashboard. Screenshot review is manual rather than pixel-diff gating.

## Final local run

All 17 Playwright journeys passed in 3.1 minutes, with the local PostgreSQL, FastAPI, document worker and Edge harness. The final run exercised the direct health endpoint, the private workspace export, source review and reconciliation, report download, graph path selection, dark and light controls, keyboard node and edge selection, and PNG download after explicit confirmation. The first UI pass exposed an obsolete public health-link expectation. A subsequent PNG test initially dismissed the required confirmation. Both tests now verify the intended user action. No customer service was used.

The final pass recorded 924 ms to the initial home heading and 460 ms to first paint. Repeat timings are in the table above. Entry into the case study took 375–978 ms and opening the graph took 537–609 ms. The four largest optimized JavaScript chunks measured 374,522, 229,533, 170,910 and 112,594 bytes on disk. These are individual assets, not a sum of initial page transfers. No earlier optimized bundle inventory was captured. No general performance improvement is claimed.

The Next.js production build, TypeScript, ESLint, Prettier, 14 frontend unit tests, Python publication regression, focused Ruff checks and whitespace checks passed. The browser run used local provider substitutes. Existing deployments still require their own configuration, migration review and operational checks.
