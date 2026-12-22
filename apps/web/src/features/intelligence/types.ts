export type WindowSpec = {
  start: string;
  end: string;
  periods: number;
  multiple: number;
  threshold: string | null;
  currency: string | null;
};
export type Entity = {
  id: string;
  label: string;
  kind: string;
  records: string[];
  degree: number;
  component: number;
  centrality: number;
  bridge: number | null;
};
export type Edge = {
  source: string;
  target: string;
  relation: string;
  records: string[];
  confirmed: boolean;
};
export type Finding = {
  id: string;
  category: string;
  rule: string;
  subject: string;
  observed: string;
  baseline: string;
  currency: string | null;
  records: string[];
  explanation: string;
  version: string;
  constituents: string[];
};
export type Proof = {
  record: string;
  document: string;
  version: number;
  revision: number;
  extraction: string;
  facts: string[];
  category: string;
  amount: string | null;
  currency: string | null;
  day: string;
};
export type Summary = {
  id: string;
  created: string;
  window: WindowSpec;
  reconciliation: number;
  stale: boolean;
};
export type Run = Summary & {
  analysis: {
    nodes: Entity[];
    edges: Edge[];
    evidence: Proof[];
    findings: Finding[];
    metrics: Record<string, string>;
    exclusions: Record<string, number>;
  };
  decisions: {
    finding: string;
    actor: string;
    note: string;
    action: string;
    at: string;
  }[];
};
export const readable = (s: string) => s.replaceAll("_", " ");
export const colors: Record<string, [string, string]> = {
  payer: ["#c6a1ff", "#6c3eb1"],
  recipient: ["#79e2ce", "#107665"],
  account_holder: ["#ffc38f", "#945316"],
  supplier: ["#66e7d2", "#087e72"],
  customer: ["#ad9af5", "#6a46be"],
  payment: ["#82e99d", "#20804a"],
  invoice: ["#92c8ff", "#2865b3"],
  transaction: ["#f5ac77", "#ae5412"],
  account: ["#ffc66d", "#995402"],
  identifier: ["#f395cf", "#ac3577"],
  adjustment: ["#fc9690", "#b53b3b"],
  individual: ["#f6b1ec", "#993182"],
};
export const tint = (kind: string, dark: boolean) =>
  (colors[kind] || ["#bcc6cf", "#546273"])[dark ? 0 : 1];
