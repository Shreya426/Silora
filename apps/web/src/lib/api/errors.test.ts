import { it, expect } from "vitest";
import { errorMessage, requestError } from "./errors";
it("discards arbitrary response, exception and reference text", () => {
  for (const status of [400, 401, 403, 409, 422, 429, 500, 503, 504]) {
    expect(
      errorMessage(requestError(status, "private SQL", "private token")),
    ).not.toContain("private");
  }
  expect(errorMessage(new Error("private credential"))).not.toContain(
    "private",
  );
});
it("preserves an opaque support reference", () => {
  const id = "10000000-0000-4000-8000-000000000001";
  expect(errorMessage(requestError(500, "stack trace", id))).toContain(id);
});
