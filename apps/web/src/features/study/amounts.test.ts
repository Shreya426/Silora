import { expect, it } from "vitest";
import { paise, displayPaise } from "./amounts";
it("sums decimal strings without rounding away paise", () => {
  expect(displayPaise(paise("0.1") + paise("0.20"))).toBe("₹0.3");
  expect(displayPaise(paise("-20000.05"))).toBe("−₹20,000.05");
  expect(displayPaise(paise("9007199254740993.01"))).toBe(
    "₹9,00,71,99,25,47,40,993.01",
  );
  expect(() => paise("1.001")).toThrow();
});
