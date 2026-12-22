import { test, expect } from "@playwright/test";
test("public entry timings", async ({ page }) => {
  for (const path of ["/", "/login", "/register", "/", "/login"]) {
    const start = Date.now();
    await page.goto(path);
    await expect(page.locator("h1").first()).toBeVisible();
    console.log(
      path,
      Date.now() - start,
      await page.evaluate(() => {
        const files = performance.getEntriesByType(
          "resource",
        ) as PerformanceResourceTiming[];
        return {
          paint: performance.getEntriesByName("first-contentful-paint")[0]
            ?.startTime,
          scripts: files
            .filter((r) => r.name.includes(".js"))
            .sort((a, b) => b.decodedBodySize - a.decodedBodySize)
            .slice(0, 3)
            .map((r) => [r.name.split("/").pop(), r.decodedBodySize]),
        };
      }),
    );
  }
});
