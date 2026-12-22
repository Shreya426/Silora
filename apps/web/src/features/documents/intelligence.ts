export type Summary = {
  document_id: string;
  job_id: string | null;
  status: string | null;
  attempt_count: number;
  max_attempts: number;
  requested_by: string;
  error_code: string | null;
  next_attempt_at: string;
  category: string | null;
  version: number | null;
  result_status: string | null;
};
export type Job = Omit<Summary, "job_id"> & { id: string; created_at: string };
type Confidence = {
  confidence: string | null;
  confidence_reason: string | null;
};
export type Fact = Confidence & {
  id: string;
  fact_type: string;
  raw_value: string;
  normalized_value: string | null;
  extraction_method: string;
  extractor_version: string;
  row_index: number | null;
  source_locator: {
    page?: number;
    row?: number;
    column?: number;
    table?: number;
    box?: number[];
    span?: number[];
    paragraph?: number;
    normalization?: string;
    engine_version?: string;
  };
};
export type Finding = {
  field_path: string;
  code: string;
  row_index?: number | null;
  explanation?: string;
};
export type Version = {
  id: string;
  version: number;
  job_id: string;
  review_revision: number;
  missing_fields: string[];
  validation_errors: Finding[];
};
export type ReviewData = {
  extraction: Version;
  fields: Fact[];
  corrections: Record<string, string>;
  page_methods: string[];
  classification: Confidence & { category: string | null; decision: string };
  more_history: boolean;
  history: {
    revision: number;
    action: string;
    created_at: string;
    reviewer_id: string;
    fact_id?: string;
    prior_value?: string;
    new_value?: string;
    note?: string;
  }[];
};
export function confidence(value: Confidence) {
  return value.confidence == null
    ? "Confidence unavailable · " +
        (value.confidence_reason || "No score supplied")
    : "Confidence " + value.confidence;
}
export function validity(field: Fact, issues: Finding[]) {
  const matches = issues.filter(
    (i) =>
      i.field_path === field.fact_type.replace(/\.candidate$/, "") &&
      (i.row_index == null || i.row_index === field.row_index),
  );
  if (matches.some((i) => i.code === "conflict")) return "Conflicting";
  if (matches.some((i) => i.code === "duplicate")) return "Uncertain";
  if (matches.length) return "Invalid";
  return field.normalized_value == null ? "Unavailable" : "Valid";
}
export const readable = (text?: string | null) =>
  text?.replaceAll("_", " ") || "Not processed";
