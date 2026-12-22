import { expect, it } from "vitest";
import { money } from "../../lib/format";
import { caseSchema, statusOptions } from "./validation";

it("limits available transitions", () => {
  expect(statusOptions("draft").map(([status]) => status)).toEqual([
    "draft",
    "open",
  ]);
  expect(statusOptions("review").map(([status]) => status)).not.toContain(
    "archived",
  );
});
it("keeps paise exact for large disputed amounts", () => {
  expect(money("9999999999999999.95")).toBe("₹9,99,99,99,99,99,99,999.95");
  expect(caseSchema.shape.disputed_amount.safeParse("1.234").success).toBe(
    false,
  );
  expect(caseSchema.shape.disputed_amount.safeParse("0.10").success).toBe(true);
  expect(caseSchema.shape.title.safeParse("   ").success).toBe(false);
});
