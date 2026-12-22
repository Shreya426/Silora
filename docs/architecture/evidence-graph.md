# Evidence graph

PostgreSQL owns every durable relationship. Use indexed joins for a document, fact or discrepancy lookup. Build a temporary NetworkX MultiDiGraph only for investigations needing multi-hop paths or several relationships between the same nodes.

- Load only rows visible to the authorized caller in one workspace and case. Check both endpoints before adding an edge. Use typed IDs for documents, facts, transactions and discrepancies. Keep source text outside the graph.
- Map document-to-fact provenance and fact-to-transaction references from foreign keys. Map explicit evidence links using their stored relation, direction, locator and link ID. A fact-only or discrepancy-only row does not establish an unstated counterparty. Flag incomplete links for review.
- Bound nodes, edges, depth, runtime and result count. Track visited nodes, use stable ordering and label truncated results. Avoid enumerating every simple path. Discard the graph after use and reauthorize on resume.
- Return supporting and contradicting paths with source references. Missing links indicate gaps. Reachability, frequency and centrality cannot establish truth or liability. Persist decisions through reviewed SQL records only.

Test cycles, parallel and contradictory edges, orphan references, cross-case substitution, membership revocation and oversized graphs. No graph database, global graph cache or independent vector store is planned.
