import { test, expect } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { installAccountFixture } from "./account-fixture";
installAccountFixture();
const folder = "../../docs/ui";
for (const [width, height] of [
  [1440, 950],
  [1024, 820],
  [768, 1024],
  [390, 844],
]) {
  test("financial case study " + width, async ({ page }) => {
    test.setTimeout(110000);
    mkdirSync(folder, { recursive: true });
    await page.setViewportSize({ width, height });
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (e) => {
      if (e.type() === "error")
        errors.push(e.location().url + " " + e.text().slice(0, 120));
    });
    page.on("request", (r) => {
      if (
        r.url().includes("/api/v1/") &&
        !/workspaces(\/sahya)?$/.test(r.url())
      )
        errors.push("Unexpected API request");
    });
    page.on("response", (r) => {
      if (r.status() >= 400)
        errors.push(String(r.status()) + new URL(r.url()).pathname);
    });
    async function capture(name: string) {
      await expect
        .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
        .toBeLessThanOrEqual(width);
      if (width === 1440 || width === 390 || name === "overview")
        await page.screenshot({
          path: folder + "/" + name + "-" + width + ".png",
          fullPage: true,
          animations: "disabled",
        });
    }
    await page.goto("/");
    await expect(
      page.getByText("Follow the money.", { exact: false }),
    ).toBeVisible();
    await expect(
      page.locator(
        "[data-nextjs-dialog-overlay]:visible, [data-nextjs-dev-tools-button]:visible",
      ),
    ).toHaveCount(0);
    await page.getByRole("button", { name: "Show characters" }).click();
    await expect(page.locator("#password")).toHaveAttribute("type", "text");
    await expect(page.locator("input[type=email]:invalid")).toHaveCount(1);
    await expect(
      page.getByRole("button", { name: "Continue with Google" }),
    ).toBeEnabled();
    await capture("entry");
    const time = Date.now();
    await expect(page.locator('a[href*="explore"]')).toHaveCount(0);
    await page.getByRole("button", { name: "Continue with Google" }).click();
    await expect(page.getByText("₹4,90,000", { exact: true })).toBeVisible();
    console.log("overview navigation", width, Date.now() - time);
    await expect(
      page.getByText(/Fictional case study · Read only/),
    ).toBeVisible();
    await capture("overview");
    await page.getByLabel("Open Silora AI").click();
    await page
      .getByLabel("Ask Silora", { exact: true })
      .fill("Why is INV-241 outstanding?");
    await page.getByLabel("Ask Silora", { exact: true }).press("Enter");
    await expect(page.locator(".ai-result")).toContainText("₹1,80,000");
    await expect(page.locator(".ai-result")).toContainText("CAN-241-4");
    await capture("assistant");
    await page.getByLabel("Minimize assistant").click();
    await page.getByLabel("Filter exposure").selectOption("Settled");
    await expect(page.locator(".exposure")).toHaveCount(2);
    async function nav(name: string) {
      if (width <= 900)
        await page.getByRole("button", { name: "Open navigation" }).click();
      await page
        .locator("aside")
        .getByRole("button", { name, exact: true })
        .click();
    }
    if (width === 1440) {
      await nav("Counterparties");
      await expect(page.getByText(/Invoice exposure and dated/)).toBeVisible();
      await nav("Anomalies");
      await expect(page.getByText("Exceptions to investigate")).toBeVisible();
      await nav("Reconciliation");
      await expect(
        page.getByText(/Keep the transfer unallocated/),
      ).toBeVisible();
    }
    await nav("Cases");
    await page.getByLabel("Search records").fill("Kaveri");
    await expect(page.locator(".ledger-row")).toHaveCount(2);
    await page.getByText("Newest first").click();
    await nav("Documents");
    await expect(page.locator(".ledger-row")).toHaveCount(16);
    await expect(page.getByText("Extracted record")).toBeVisible();
    await nav("Transactions");
    await expect(
      page.getByRole("heading", { name: "Transactions", exact: true }),
    ).toBeVisible();
    await page.getByLabel("Status", { exact: true }).selectOption("Suggested");
    await expect(page.getByText(/Excluded until/)).toBeVisible();
    await page.getByText("Review case", { exact: true }).click();
    await expect(page.getByLabel("Review invoice")).toHaveValue("INV-241");
    await expect(page.getByText(/has not reduced/)).toBeVisible();
    await capture("review");
    await page.getByText("Preview report").click();
    const download = page.waitForEvent("download");
    await page.getByText("Export report").click();
    expect((await download).suggestedFilename()).toContain(
      "fictional-case-INV-241",
    );
    const graph = Date.now();
    await page.getByText("Trace relationships").click();
    await expect(page.getByLabel("Evidence relationship graph")).toBeVisible();
    console.log("graph navigation", width, Date.now() - graph);
    await page.getByLabel("Zoom in").click();
    await page.getByLabel("Fit graph").click();
    await capture("graph");
    await page.getByText("Trace two Kaveri payments").click();
    await expect(
      page.getByText(
        /PAY-241-1 → INV-241 → Kaveri Pumps → INV-245 → PAY-245-1/,
      ),
    ).toBeVisible();
    await page.getByLabel("Light graph").click();
    await page
      .getByRole("button", { name: "INV-241", exact: true })
      .press("Enter");
    await expect(page.getByText(/INV-241 · 5 confirmed links/)).toBeVisible();
    await page.getByRole("button", { name: "Dark graph" }).click();
    const png = page.waitForEvent("download", { timeout: 15000 });
    page.once("dialog", async (dialog) => {
      expect(dialog.type()).toBe("confirm");
      expect(dialog.message()).toContain("visible evidence labels");
      await dialog.accept();
    });
    await page.getByLabel("Save PNG").click();
    expect((await png).suggestedFilename()).toBe(
      "fictional-case-relationships.png",
    );
    await page.getByLabel("Search graph").fill("Kaveri");
    await page.getByLabel("Search graph").clear();
    await page
      .getByRole("button", { name: "INV-241 possible payment CAN-241-4" })
      .press("Enter");
    await expect(
      page.getByRole("button", { name: /Bank statement · entry CAN-241-4/ }),
    ).toBeVisible();

    await page.getByLabel("Profile menu").click();
    await page.getByRole("button", { name: "Log out" }).click();
    await expect(page).toHaveURL(/\/login$/);
    expect(errors).toEqual([]);
  });
}

test("activity filters and assistant recovery preserve evidence scope", async ({
  page,
}) => {
  test.setTimeout(100000);
  await page.goto("/");
  await expect(page.locator('a[href*="explore"]')).toHaveCount(0);
  await page.getByRole("button", { name: "Continue with Google" }).click();
  const bars = page.locator(".payment-timeline button");
  await expect(bars.first()).toBeVisible();
  await page.getByLabel("From", { exact: true }).fill("2026-12-14");
  await expect(bars).toHaveCount(1);
  await page.getByText("All dates", { exact: true }).click();
  await expect(bars.nth(1)).toBeVisible();
  await page.getByLabel("Open Silora AI").click();
  await page.route(
    "**/explore/assistant",
    (route) => route.fulfill({ status: 503, body: "Unavailable" }),
    { times: 1 },
  );
  await page
    .getByText("Why is this invoice outstanding?", { exact: true })
    .click();
  const retry = page.getByRole("button", { name: "Retry", exact: true });
  await expect(retry).toBeVisible();
  const start = Date.now();
  const response = page.waitForResponse(
    (r) => r.url().endsWith("/explore/assistant") && r.ok(),
  );
  await retry.click();
  expect((await response).headers()["content-type"]).toContain("ndjson");
  console.log("assistant response headers ms", Date.now() - start);
  const evidence = page.locator(".ai-source").filter({ hasText: "CAN-241-4" });
  await expect(evidence).toBeVisible();
  console.log("assistant cited answer ms", Date.now() - start);
  await expect(
    page.getByText("Review allocation", { exact: true }),
  ).toHaveCount(0);
  await evidence.click();
  await expect(page.getByRole("heading", { name: /CAN-241-4/ })).toBeVisible();
  await expect(page.getByText(/Excluded until/)).toBeVisible();
  await page.getByLabel("Open Silora AI").click();
  const input = page.getByLabel("Ask Silora", { exact: true });
  await input.fill("Confirm the payment for INV-241");
  await input.press("Enter");
  await expect(page.getByText(/No business record has changed/)).toBeVisible();
  await expect(page.locator(".ai-proposal")).toHaveCount(0);
});

test("direct overview accepts the first date input", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await page.waitForURL("**/dashboard");
  await page.goto("/explore");
  await page.getByLabel("From", { exact: true }).fill("2026-12-14");
  await expect(page.locator(".payment-timeline button")).toHaveCount(1);
});
