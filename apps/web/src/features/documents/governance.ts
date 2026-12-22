type Status = "ready" | "failed" | "legacy";
export interface Privacy {
  status: Status;
  policy: string;
  mode: string;
  pages: {
    page: number;
    preview: string;
    detections: {
      entity: string;
      start: number;
      end: number;
      recognizer: string;
      sensitivity: string;
      status: string;
      finding: string;
      confidence: null;
    }[];
    mapping: {
      source_start: number;
      source_end: number;
      output_start: number;
      output_end: number;
    }[];
  }[];
}
export type Decision = "same" | "distinct" | "defer";
export interface Pair {
  left_id: string;
  right_id: string;
  source: string;
  candidate: string;
  source_fact: string;
  candidate_fact: string;
  document_id: string;
  extraction_id: string;
  reason: "conflict" | "identifier" | "alias";
  revision: number;
  decision: Decision | null;
  reviewer_id: string | null;
  created_at: string | null;
}
export interface Standardization {
  status: Status;
  corrected: boolean;
  revision?: number;
  projection?: "pending" | "failed" | "ready";
  duplicates: string[];
  canonical: {
    path: string;
    row: number | null;
    version: string;
    transformation: string;
    value: string | null;
    status: string;
    reason: string | null;
  }[];
  entities: {
    path: string;
    kind: string;
    display: string;
    alias: string;
    identifier: string | null;
  }[];
  pairs: Pair[];
}
export function unavailable(status: Status) {
  return status === "legacy"
    ? "This version predates governance. Process the original again to create a new version."
    : "Privacy processing failed. The original and extraction are preserved. Reprocess to retry.";
}
