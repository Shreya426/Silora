import { expect, it } from "vitest";
import { label, overview, type Entry } from "./contracts";

it("counts posted allocations separately from unresolved comparisons", () => {
  expect(
    overview({
      records: 5,
      allocated: 1,
      partially_settled: 1,
      unmatched: 3,
      review: 3,
    }),
  ).toEqual([
    ["Financial records", 5],
    ["Matched", 1],
    ["Partial", 1],
    ["Unmatched", 3],
    ["Review", 3],
  ]);
});
it("preserves amount precision and statement row identity in the record label", () => {
  const row = {
    id: "synthetic:1",
    category: "bank_statement",
    invoice_refs: ["INV-001"],
    row: 1,
    amount: "100000000000000001.09",
    currency: "INR",
  } as Entry;
  expect(label(row)).toContain("INV-001 row 2 INR 100000000000000001.09");
});
