import { expect, test } from "vitest";
import { cn } from "./utils";
test("merges Tailwind overrides", () =>
  expect(cn("px-2", false, "px-4")).toBe("px-4"));
