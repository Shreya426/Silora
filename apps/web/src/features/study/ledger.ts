import type data from "./book.json";
import type { Entity, Edge } from "../intelligence/types";
export type Invoice = Omit<(typeof data.cases)[number], "gross"> & {
  gross: number | string;
};
export type Entry = Omit<(typeof data.rows)[number], "amount" | "day"> & {
  day: string | number;
  amount: string | number;
  document?: string;
  version?: number;
  locator?: string;
  basis?: string;
};
export type Ledger = {
  issuer: string;
  summary?: typeof data.summary;
  reviews?: Record<string, (typeof data.reviews)[keyof typeof data.reviews]>;
  sources?: Record<string, (typeof data.sources)[keyof typeof data.sources]>;
  cases: Invoice[];
  rows: Entry[];
  totals: Record<string, string>;
  nodes?: Entity[];
  edges?: Edge[];
  path?: string[];
  version?: number;
  excluded?: number;
};
export const sections = [
  "Overview",
  "Cases",
  "Documents",
  "Transactions",
  "Reconciliation",
  "Counterparties",
  "Evidence graph",
  "Anomalies",
  "Investigations",
  "Reports",
] as const;
export type Section = (typeof sections)[number];
export type Open = (page: Section, invoice?: string, entry?: string) => void;
export const day = (r: Entry) =>
  typeof r.day === "number" ? r.day + " Dec 2026" : r.day;
export const label = (s: string) => s.replaceAll("_", " ");
export const inr = (v: string | number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(typeof v === "string" && !v.includes(".") ? BigInt(v) : Number(v));
export const source = (r: Entry) =>
  r.locator ||
  (r.kind === "payment" || r.kind === "reversal"
    ? "Bank statement · entry " + r.id
    : label(r.kind) + " · " + r.id);
export const forCase = (book: Ledger, id: string) =>
  book.rows.filter((r) => r.invoice === id);
export const issue = (book: Ledger, c: Invoice) =>
  forCase(book, c.id).some((r) => ["Suggested", "Deferred"].includes(r.status))
    ? "Unconfirmed comparison"
    : Number(c.returned)
      ? "Payment returned"
      : c.status === "settled"
        ? ""
        : !Number(c.paid)
          ? "No confirmed payment"
          : "Remaining balance";
