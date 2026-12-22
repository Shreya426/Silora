# ADR-014 · Isolate native conversion and broker original reads

Accepted for implementation. Deployment verification remains open.

Native document parsers handle hostile evidence. Giving the parser network access or the coordinator a reusable Storage credential expands the impact of compromise. Use a separate Unix socket broker in staging and production. It resolves a live lease through PostgreSQL, verifies the generated key and serves only the bound original. Limit converter mounts and resources with Linux namespaces and prlimit. Keep direct development Storage access for synthetic Windows tests.

This adds one private process, Linux deployment requirements and a socket permission boundary. A coordinator can still claim eligible work across tenants. Broker compromise can expose Storage. Validate controls on the deployment host, use independent runtime secrets and monitor access before rollout. See the [deployment gate](../document-intelligence.md).
