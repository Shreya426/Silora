import { expect, it, vi, afterEach } from "vitest";
afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});
it("normalizes a configured API URL", async () => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "https://api.example/");
  expect((await import("./env")).apiUrl).toBe("https://api.example");
});
it("rejects unsafe URL schemes", async () => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "javascript:alert(1)");
  await expect(import("./env")).rejects.toThrow();
});
