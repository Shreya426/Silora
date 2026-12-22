# ADR 011 · Local versioned governance

Keep processing local in the existing worker. Reuse the parsed stream without persisting another raw page corpus. Store masked previews separately from immutable machine facts and restrict canonical representations to reviewers through scoped functions. Use typed response allowlists and suppress unrecognized prose so missed detections do not flow into the preview. Group exact aliases without automatic identity merges. Preserve correction events separately and block decisions on corrected snapshots.

Tradeoffs include model memory in the coordinator, conservative loss of readable context, delayed visibility until publication and reprocessing for legacy reports. Revisit access auditing, scale and corrected-source regeneration before deployment. [Implementation](../reports/phase-5.md).
