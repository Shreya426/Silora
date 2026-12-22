import { expect, it } from "vitest";
import { confidence, validity, type Fact } from "./intelligence";
it("keeps zero confidence separate from unavailable and conflicting values", () => {
  expect(confidence({ confidence: "0", confidence_reason: null })).toBe(
    "Confidence 0",
  );
  expect(
    confidence({ confidence: null, confidence_reason: "Unknown" }),
  ).toContain("unavailable");
  const field = { fact_type: "invoice.total", normalized_value: null } as Fact;
  expect(validity(field, [])).toBe("Unavailable");
  expect(
    validity(field, [{ field_path: "invoice.total", code: "conflict" }]),
  ).toBe("Conflicting");
});

import { unavailable } from "./governance";
it("distinguishes legacy versions from a failed privacy operation", () => {
  expect(unavailable("legacy")).toContain("predates");
  expect(unavailable("failed")).toContain("failed");
});
