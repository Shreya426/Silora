import fs from "node:fs";
import { chromium, expect } from "@playwright/test";
import { spawn, spawnSync } from "node:child_process";
(async () => {
  const { email, password, url, key, tag } = JSON.parse(
    fs.readFileSync(0, "utf8"),
  );
  const base = "http://127.0.0.1:3387";
  const server = spawn(
    process.execPath,
    [
      "node_modules/next/dist/bin/next",
      "dev",
      "--hostname",
      "127.0.0.1",
      "--port",
      "3387",
    ],
    {
      stdio: "ignore",
      env: {
        ...process.env,
        SILORA_E2E: "1",
        NEXT_TELEMETRY_DISABLED: "1",
        NEXT_PUBLIC_API_URL: "http://127.0.0.1:8387",
        FRONTEND_ORIGIN: base,
        NEXT_PUBLIC_SUPABASE_URL: url,
        NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY: key,
      },
    },
  );
  let browser,
    page,
    stage = "boot";
  try {
    for (let i = 0; i < 60; i++) {
      if (server.exitCode !== null) throw Error();
      try {
        const r = await fetch(base + "/login");
        if (r.ok) break;
      } catch {}
      await new Promise((r) => setTimeout(r, 500));
    }
    if (server.exitCode !== null) throw Error();
    browser = await chromium.launch({ channel: "msedge" });
    page = await browser.newPage({ viewport: { width: 1366, height: 940 } });
    page.setDefaultTimeout(30000);
    const button = (name) => page.getByRole("button", { name, exact: true }),
      link = (name) => page.getByRole("link", { name, exact: true }),
      field = (name) => page.getByLabel(name, { exact: true });
    const heading = async (name) =>
      page.getByRole("heading", { name, exact: true }).waitFor();
    async function onboard(n) {
      await heading("Create a business workspace");
      await field("Business name").fill(tag + n);
      await field("City").fill("Pune");
      await button("Create workspace").click();
      await heading("Silora dashboard");
      await heading("No cases yet");
    }
    async function create(title, amount, status) {
      await link("New case").click();
      await heading("New case");
      await field("Case title").fill(title);
      await field("Buyer name").fill("Example Industries");
      await field("Disputed amount").fill(amount);
      await page.locator("select[name=status]").selectOption(status);
      await button("Create case").click();
      await heading(title);
    }
    stage = "anonymous redirect";
    await page.goto(base + "/dashboard");
    await page.waitForURL(base + "/login");
    stage = "login";
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill(password);
    await button("Log in").click();
    stage = "first workspace";
    await onboard(0);
    console.log("PASS login and initial workspace");
    stage = "first case";
    await create("Overdue invoice", "15400.50", "awaiting_evidence");
    const firstCase = page.url();
    await button("Edit case").click();
    await heading("Edit case");
    stage = "editing";
    await field("Case title").fill("April invoice dispute");
    await page.locator("select[name=priority]").selectOption("high");
    await button("Save changes").click();
    await heading("April invoice dispute");
    await page.reload();
    await heading("April invoice dispute");
    console.log("PASS create edit and reload");
    stage = "original upload";
    const original = Buffer.from("Invoice,Amount\nExample,15400.50\n");
    await field("Original file").setInputFiles({
      name: "example.csv",
      mimeType: "text/csv",
      buffer: original,
    });
    await button("Upload original").click();
    await button("Download example.csv").waitFor();
    await page.reload();
    await button("Download example.csv").waitFor();
    const downloaded = page.waitForEvent("download");
    await button("Download example.csv").click();
    const file = await downloaded;
    if (!fs.readFileSync(await file.path()).equals(original)) throw Error();
    await page
      .getByText("Document uploaded", { exact: false })
      .first()
      .waitFor();
    console.log("PASS upload persist timeline and download");
    stage = "second case";
    await link("Cases").first().click();
    await create("Shipment shortfall", "600.25", "review");
    stage = "dashboard";
    await link("Overview").click();
    await heading("Silora dashboard");
    await page.getByText("₹16,000.75", { exact: true }).waitFor();
    for (const label of ["Awaiting evidence", "Under review"])
      await expect(
        page
          .locator(".stats section")
          .filter({ hasText: label })
          .locator("strong"),
      ).toHaveText("1");
    console.log("PASS persisted dashboard");
    stage = "filters";
    await link("Cases").first().click();
    await field("Search cases").fill("April");
    await button("Run search").click();
    await link("April invoice dispute").waitFor();
    await expect(link("Shipment shortfall")).toHaveCount(0);
    await field("Search cases").fill("");
    await button("Run search").click();
    await link("Shipment shortfall").waitFor();
    await field("Filter status").selectOption("review");
    await link("Shipment shortfall").waitFor();
    await expect(link("April invoice dispute")).toHaveCount(0);
    await link("Shipment shortfall").click();
    await button("Edit case").click();
    await page.locator("select[name=status]").selectOption("resolved");
    await button("Save changes").click();
    await button("Reopen").click();
    await button("Edit case").waitFor();
    stage = "archive";
    page.once("dialog", (dialog) => dialog.accept());
    await button("Archive").click();
    await page.getByText("Archived", { exact: true }).first().waitFor();
    await expect(button("Edit case")).toHaveCount(0);
    console.log("PASS filter resolve reopen archive");
    stage = "second workspace";
    await link("Add workspace").click();
    await onboard(1);
    await create("Other business", "10.00", "open");
    await page.goto(firstCase);
    await page.getByRole("alert").first().waitFor();
    await expect(button("Download example.csv")).toHaveCount(0);
    stage = "workspace switch";
    await field("Switch workspace").selectOption({ label: tag + "0" });
    await heading("Silora dashboard");
    await link("April invoice dispute").waitFor();
    await page.reload();
    await link("April invoice dispute").waitFor();
    console.log("PASS tenant isolation and persisted switching");
    stage = "mobile";
    await page.setViewportSize({ width: 390, height: 844 });
    await button("Open navigation").click();
    await link("Documents").first().click();
    await button("Download example.csv").waitFor();
    if (
      await page.evaluate(
        () => document.documentElement.scrollWidth > innerWidth,
      )
    )
      throw Error();
    stage = "logout";
    await page.getByLabel("Profile menu").click();
    await button("Log out").click();
    await page.waitForURL(base + "/login");
    await page.goto(base + "/dashboard");
    await page.waitForURL(base + "/login");
    console.log("PASS mobile and logout");
  } catch (e) {
    console.log("FAIL browser " + stage);
    console.log("FAIL " + e.name.replace(/[^a-zA-Z]/g, ""));
    process.exitCode = 1;
  } finally {
    if (browser) await browser.close();
    if (server.exitCode === null)
      spawnSync("taskkill.exe", ["/pid", String(server.pid), "/t", "/f"], {
        stdio: "ignore",
      });
  }
})().catch(() => {
  console.log("FAIL browser start");
  process.exitCode = 1;
});
