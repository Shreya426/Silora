import { test, expect } from "@playwright/test";
test("Silora entry offers authentication and keeps operational checks off the public page", async ({
  page,
  request,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("link", { name: "Silora", exact: true }),
  ).toHaveAttribute("href", "/");
  await expect(
    page.getByRole("heading", { name: "Welcome back" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Check API health" }),
  ).toHaveCount(0);
  await expect(page.locator('a[href$="/health"]')).toHaveCount(0);
  await expect(page.locator('a[href*="explore"]')).toHaveCount(0);
  await expect(
    page.getByRole("link", { name: "Create account" }),
  ).toHaveAttribute("href", "/register");
  if (process.env.SILORA_LOCAL_PIPELINE === "1") {
    const response = await request.get("http://127.0.0.1:55440/health");
    expect(response.status()).toBe(200);
    expect(await response.json()).toMatchObject({ status: "ok" });
  }
});
