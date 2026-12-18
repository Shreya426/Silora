import { test, expect } from "@playwright/test";
test("renders the Silora placeholder", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Silora" })).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Check API health" }),
  ).toHaveAttribute("href", /\/health$/);
});
