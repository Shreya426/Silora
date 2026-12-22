export type Fact = {
  id: string;
  path: string;
  raw: string;
  correction: number | null;
  value: string | null;
  status: string;
  transformation: string | null;
  locator: Record<string, unknown>;
  method: string;
  extractor: string;
};
export type Entry = {
  id: string;
  document: string;
  extraction: string;
  version: number;
  revision: number;
  kind: string;
  category: string;
  row: number | null;
  reference: string | null;
  invoice_refs: string[];
  original_reference: string | null;
  amount: string | null;
  currency: string | null;
  fee: string | null;
  direction: string | null;
  date_value: string | null;
  missing: string[];
  issues: string[];
  fields: Fact[];
};
export type Pair = {
  id: string;
  invoice: string;
  event: string;
  matched: string[];
  missing: string[];
  conflicts: string[];
  differences: string[];
  eligible: boolean;
  original: string | null;
};
export type Finding = {
  id: string;
  records: string[];
  code: string;
  kind: string;
  resolved: boolean;
};
export type Decision = {
  action: "confirm" | "reject" | "defer" | "start" | "resolve" | "reopen";
  note: string;
  amount: string | null;
  target: string;
  include_fee: boolean;
};
export type Result = {
  links: { first: string; second: string; rule: string; conflicts: string[] }[];
  records: Entry[];
  balances: {
    record: string;
    status: string;
    remaining: string | null;
    fees: string;
    adjustments: string;
    paid: string;
    returned: string;
  }[];
  outstanding: Record<string, string>;
  counts: Record<string, number>;
  candidates: Pair[];
  findings: Finding[];
  decisions: Record<string, Decision>;
};
export type Review = {
  version: number;
  digest: string;
  stale: boolean;
  result: Result;
  history: {
    version: number;
    actor: string;
    created_at: string;
    command: Decision;
  }[];
};
export function label(r: Entry) {
  return [
    r.category.replaceAll("_", " "),
    r.reference,
    r.invoice_refs.join(", "),
    r.row !== null ? "row " + (r.row + 1) : "",
    r.currency,
    r.amount,
    "· " + r.id.slice(0, 8),
  ]
    .filter(Boolean)
    .join(" ");
}
export function overview(counts: Record<string, number>) {
  return [
    ["Financial records", counts.records || 0],
    ["Matched", (counts.settled || 0) + (counts.allocated || 0)],
    [
      "Partial",
      (counts.partially_allocated || 0) + (counts.partially_settled || 0),
    ],
    ["Unmatched", counts.unmatched || 0],
    ["Review", counts.review || 0],
  ] as const;
}
