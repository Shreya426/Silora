import { test, expect } from "@playwright/test";
import { installAccountFixture } from "./account-fixture";
installAccountFixture();
test("dated charts, scoped evidence and read-only assistant drill-down", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 950 });
  await page.goto("/");
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await page.getByLabel("Chart period").selectOption("Daily");
  await page.getByLabel("Inspect chart date").selectOption("14 Dec 2026");
  await expect(page.locator(".chart-key")).toContainText("₹3,15,000");
  await page.getByLabel("Open Silora AI").click();
  await page
    .getByRole("button", { name: "List all outstanding invoices" })
    .click();
  await expect(page.locator(".ai-result .ai-source")).toHaveCount(4);
  await page
    .locator(".ai-result .ai-source")
    .filter({ hasText: "INV-241" })
    .click();
  await expect(page.locator(".bridge")).toContainText("₹1,80,000");
  await expect(page.locator(".comparison")).toContainText(
    "excluded from balance",
  );
  await expect(page.locator(".ai-proposal")).toHaveCount(0);
  const nav = async (name: string) =>
    page.locator("aside").getByRole("button", { name, exact: true }).click();
  for (const name of [
    "Cases",
    "Documents",
    "Transactions",
    "Counterparties",
    "Anomalies",
    "Investigations",
    "Reports",
  ]) {
    await nav(name);
    await expect(
      page.getByRole("heading", { name, exact: true }),
    ).toBeVisible();
    if (name === "Documents")
      await expect(page.locator(".paper")).toContainText("Source extract");
    if (name === "Anomalies") {
      await page.getByRole("button", { name: /Payment returned · 1/ }).click();
      await expect(page.locator(".flag")).toHaveCount(1);
    }
    if (name === "Investigations") {
      await page.getByRole("button", { name: "Evidence gaps" }).click();
      await expect(page.locator(".inquiry")).toContainText(
        "Remittance advice missing",
      );
    }
    if (name === "Reports")
      await expect(page.locator(".report-sheet")).toContainText(
        "Statement of reconciliation",
      );
  }
});
