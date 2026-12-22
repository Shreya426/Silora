import { test, expect, type Page } from "@playwright/test";
import { user, state, access, installAccountFixture } from "./account-fixture";
import { readFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { randomUUID } from "node:crypto";
installAccountFixture();
async function openEmptyBusiness(page: Page) {
  await expect(page.getByText("₹4,90,000", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "My business", exact: true }).click();
  await expect(page.getByText("No cases yet")).toBeVisible();
}
test("unexpected errors show a reference without private details", async ({
  page,
}) => {
  state.internalFailure = true;
  await page.goto("/login");
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await expect(
    page.getByText(/Reference 10000000-0000-4000-8000-000000000005/),
  ).toBeVisible();
  await expect(page.getByText(/private database exception/)).toHaveCount(0);
  state.internalFailure = false;
  await page.getByRole("button", { name: "Retry" }).click();
  await openEmptyBusiness(page);
});
test("workspace navigation and private overview export", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await openEmptyBusiness(page);
  await expect(
    page.getByText("Sahya Industrial Supplies", { exact: false }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "Toggle sidebar" }).click();
  await expect(page.locator("aside")).toBeHidden();
  await page.getByRole("button", { name: "Toggle sidebar" }).click();
  const file = page.waitForEvent("download");
  await page.getByText("Export aggregate metrics").click();
  expect((await file).suggestedFilename()).toBe("silora-overview.json");
  mkdirSync("../../docs/ui", { recursive: true });
  await page.screenshot({
    path: "../../docs/ui/workspace.png",
    fullPage: true,
    mask: [
      page.locator(".switcher"),
      page.locator(".topbar nav"),
      page.locator(".page-title p"),
    ],
    maskColor: "#d0dedc",
  });
  const switcher = page.getByLabel("Switch workspace");
  const original = await switcher.inputValue();
  await switcher.selectOption("sahya");
  await expect(page.getByText("₹4,90,000", { exact: true })).toBeVisible();
  await page
    .locator("aside")
    .getByRole("button", { name: "Documents", exact: true })
    .click();
  await expect(page.locator(".ledger-row")).toHaveCount(16);
  await switcher.selectOption(original);
  await expect(page.getByText("No cases yet")).toBeVisible();
  await expect(page.locator(".ledger-row")).toHaveCount(0);
  await page.getByRole("link", { name: "Workspace settings" }).click();
  await expect(
    page.getByRole("heading", { name: "Workspace settings" }),
  ).toBeVisible();
});
test("anonymous visitors are redirected", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
});
test("registration, login, verified profile and local logout", async ({
  page,
}) => {
  await page.goto("/register");
  for (const button of ["Create account", "Log in"]) {
    await expect(page.locator('a[href*="explore"]')).toHaveCount(0);
    await expect(
      page.getByRole("button", { name: "Continue with Google" }),
    ).toBeEnabled();
    await page.getByLabel("Email").fill(user.email);
    await page.getByLabel("Password").fill(randomUUID());
    await page.getByRole("button", { name: button }).click();
    if (button === "Create account")
      await expect(page.getByRole("main").getByRole("status")).toContainText(
        "Check your email",
      );
  }
  await openEmptyBusiness(page);
  await page.getByLabel("Profile menu").click();
  await expect(page.getByText("Signed in as Synthetic profile")).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Silora dashboard" }),
  ).toBeVisible();
  await page.getByLabel("Profile menu").click();
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
});
test("Google PKCE callback uses a fixed destination and retains cookies", async ({
  page,
}) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await expect(page).toHaveURL("http://127.0.0.1:3301/dashboard");
  await openEmptyBusiness(page);
  await page.reload();
  await expect(page.getByText("No cases yet")).toBeVisible();
  await page.getByRole("link", { name: "New case" }).click();
  await page.getByLabel("Case title").fill("Synthetic");
  await page.getByLabel("Disputed amount").fill("-20");
  await page.getByRole("button", { name: "Create case" }).click();
  await expect(page.getByText(/Use a non-negative/)).toBeVisible();
});
test("Google with no membership requires explicit onboarding", async ({
  page,
}) => {
  state.hasWorkspace = false;
  await page.goto("/register");
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await expect(page.getByText("₹4,90,000", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Set up business" }).click();
  await expect(
    page.getByRole("heading", { name: "Create a business workspace" }),
  ).toBeVisible();
  await expect(page.getByLabel("Business name")).toHaveValue("");
});
test("provider cancellation, rejected codes and unavailable configuration", async ({
  page,
}) => {
  await page.goto("/auth/callback?error=access_denied");
  await expect(page.getByText(/Google sign-in was cancelled/)).toBeVisible();
  state.rejectCode = true;
  const rejected = page.waitForResponse(
    (response) =>
      response.url().includes("/auth/callback?code=") &&
      response.status() === 303,
  );
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await rejected;
  await page.waitForLoadState("load");
  await expect(page).toHaveURL(/login\?message=oauth/);
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
  state.providerEnabled = false;
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Continue with Google" }),
  ).toBeDisabled();
  await expect(page.getByText(/Google sign-in unavailable/)).toBeVisible();
});
test("workspace failures can be retried without creating a workspace", async ({
  page,
}) => {
  state.failListing = true;
  await page.goto("/login");
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await expect(page.getByText("Temporary outage")).toBeVisible();
  state.failListing = false;
  await page.getByRole("button", { name: "Retry" }).click();
  await openEmptyBusiness(page);
});

test("process, inspect, correct, resolve conflicts and review history on mobile", async ({
  page,
}) => {
  const id = randomUUID(),
    fact = randomUUID(),
    version = randomUUID();
  let status: string | null = null,
    conflict = true;
  let resolved = false;
  const events: {
    revision: number;
    action: string;
    new_value?: string;
    fact_id?: string;
    created_at: string;
    reviewer_id: string;
  }[] = [];
  await page.route("**/api/v1/workspaces/*/document**", async (route) => {
    const req = route.request(),
      path = new URL(req.url()).pathname;
    if (req.method() === "OPTIONS") return route.continue();
    expect(req.headers().authorization).toBe("Bearer " + access);
    const respond = (json: unknown, code = 200) =>
      route.fulfill({
        json,
        status: code,
        headers: { "access-control-allow-origin": "http://127.0.0.1:3301" },
      });
    if (path.endsWith("/documents"))
      return respond({
        items: [
          {
            id,
            original_name: "invoice.pdf",
            media_type: "application/pdf",
            created_at: new Date().toISOString(),
            status: "uploaded",
            size_bytes: 500,
          },
        ],
        total: 1,
        page: 1,
        page_size: 15,
      });
    if (path.endsWith("/document-summaries"))
      return respond([
        {
          document_id: id,
          status,
          job_id: status ? id : null,
          version: status === "completed" ? 2 : null,
          category: "invoice",
          result_status: "completed",
          attempt_count: 1,
          max_attempts: 3,
        },
      ]);
    if (path.endsWith("/process")) {
      status = "pending";
      return respond({ job_id: id }, 202);
    }
    if (path.endsWith("/cancel")) {
      status = "cancelled";
      return respond({ job_id: id });
    }
    if (path.endsWith("/download"))
      return route.fulfill({
        body: "%PDF-1.4\n%%EOF",
        headers: { "access-control-allow-origin": "http://127.0.0.1:3301" },
      });
    const extraction = {
      id: version,
      version: 2,
      job_id: id,
      review_revision: events.length,
      validation_errors: [],
      missing_fields: ["seller"],
    };
    if (path.endsWith("/extractions"))
      return respond([extraction, { ...extraction, id: "old", version: 1 }]);
    if (path.endsWith("/standardization"))
      return respond({
        status: "ready",
        canonical: [],
        entities: [],
        duplicates: [],
        pairs: [
          {
            left_id: fact,
            right_id: id,
            source: "Synthetic Firm",
            candidate: "Synthetic Firm Ltd",
            reason: "conflict",
            revision: resolved ? 1 : 0,
            decision: resolved ? "distinct" : null,
            reviewer_id: user.id,
          },
        ],
      });
    if (path.endsWith("/resolutions")) {
      expect(req.postDataJSON()).toEqual({
        left_id: fact,
        right_id: id,
        expected_revision: 0,
        decision: "distinct",
      });
      resolved = true;
      return respond(1);
    }
    if (path.endsWith("/reviews")) {
      const body = req.postDataJSON();
      if (conflict) {
        conflict = false;
        return respond(
          { detail: "Review state changed. Refresh and retry." },
          409,
        );
      }
      expect(body.expected_revision).toBe(events.length);
      events.unshift({
        ...body,
        revision: events.length + 1,
        created_at: new Date().toISOString(),
        reviewer_id: user.id,
      });
      return respond(events.length);
    }
    return respond({
      extraction,
      classification: {
        category: "invoice",
        decision: "known",
        confidence: null,
      },
      fields: [
        {
          id: fact,
          fact_type: "invoice.total",
          raw_value: "INR 11,800",
          normalized_value: "11800",
          source_locator: { page: 2 },
        },
      ],
      page_methods: ["docling_parse", "docling_parse"],
      corrections: events.length ? { [fact]: "11900" } : {},
      history: events,
    });
  });
  await page.goto("/login");
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await openEmptyBusiness(page);
  const started = Date.now();
  await page.addInitScript(() => {
    const metrics = { lcp: 0, cls: 0, interaction: 0 };
    Object.assign(window, { siloraLab: metrics });
    for (const type of ["largest-contentful-paint", "layout-shift", "event"]) {
      if (!PerformanceObserver.supportedEntryTypes.includes(type)) continue;
      new PerformanceObserver((list) => {
        for (const item of list.getEntries()) {
          const entry = item as PerformanceEntry & {
            hadRecentInput?: boolean;
            value?: number;
            interactionId?: number;
          };
          if (type === "largest-contentful-paint")
            metrics.lcp = entry.startTime;
          if (type === "layout-shift" && !entry.hadRecentInput)
            metrics.cls += entry.value || 0;
          if (type === "event" && entry.interactionId)
            metrics.interaction = Math.max(metrics.interaction, entry.duration);
        }
      }).observe({
        type,
        buffered: true,
        durationThreshold: 16,
      } as PerformanceObserverInit);
    }
  });
  await page.goto("/documents");
  const button = (name: string | RegExp) => page.getByRole("button", { name });
  await expect(button("Process document")).toBeVisible();
  console.log("library_ready_ms", Date.now() - started);
  if (process.env.SILORA_PERF === "1") {
    for (let i = 0; i < 5; i++) {
      const begin = Date.now();
      await page.reload();
      await expect(button("Process document")).toBeVisible();
      console.log(
        "warm_library_ms",
        Date.now() - begin,
        await page.evaluate(() => ({
          scripts: performance
            .getEntriesByType("resource")
            .filter((x) => x.name.includes(".js")).length,
          paint: performance.getEntriesByName("first-contentful-paint")[0]
            ?.startTime,
        })),
      );
    }
  }
  const interactionStart = Date.now();
  await button("Process document").click();
  await expect(button("Cancel processing")).toBeVisible();
  console.log("process_action_ms", Date.now() - interactionStart);
  await button("Cancel processing").click();
  await expect(button("Process again")).toBeVisible();
  status = "completed";
  await button("Refresh").first().click();
  await button(/Review invoice/).click();
  await button("Show page 2").click();
  await expect(page.locator("iframe[title='Original PDF']")).toHaveAttribute(
    "src",
    /#page=2/,
  );
  await page.setViewportSize({ width: 390, height: 844 });
  await button("Standardization").click();
  await expect(page.getByText("Conflicting identifiers")).toBeVisible();
  await button("Different entities").click();
  await expect(page.getByText(/distinct · Revision 1/)).toBeVisible();
  await page.getByRole("button", { name: "Extraction", exact: true }).click();
  await button("Correct").click();
  await page.getByLabel("Correction for invoice.total").fill("11900");
  await button("Save correction").click();
  await expect(page.getByRole("dialog").getByRole("alert")).toContainText(
    "Review state changed",
  );
  await button("Reload review").click();
  await expect(page.getByLabel("Correction for invoice.total")).toHaveValue(
    "11900",
  );
  await button("Save correction").click();
  await expect(page.getByText("11900", { exact: true })).toBeVisible();
  await expect(page.getByText("INR 11,800")).toBeVisible();
  await button("Confirm extraction").click();
  await expect(page.getByText(/#2 · confirmed/)).toBeVisible();
  await button("Reject extraction").click();
  await expect(page.getByText(/#3 · rejected/)).toBeVisible();
  await page.getByLabel("Extraction version").selectOption("old");
  await expect(page.getByText("Read-only extraction")).toBeVisible();
  await button("Close review").click();
  console.log(
    "document_lab",
    await page.evaluate(
      () => (window as Window & { siloraLab?: unknown }).siloraLab,
    ),
  );
});

if (process.env.SILORA_LOCAL_PIPELINE === "1") {
  test("allocate an instalment and preserve its decision across refresh", async ({
    page,
  }) => {
    test.setTimeout(180000);
    await page.goto("/login");
    await page.getByRole("button", { name: "Continue with Google" }).click();
    await openEmptyBusiness(page);
    await page.goto("/cases/10000000-0000-4000-8000-000000000001");
    await page.setViewportSize({ width: 390, height: 844 });
    const button = (name: string) =>
      page.getByRole("button", { name, exact: true });
    await button("Review transactions").click();
    await expect(button("Start review version")).toBeVisible();
    await button("Start review version").click();
    await expect(page.getByText("Version 1", { exact: true })).toBeVisible();
    await button("Comparisons").click();
    await page.locator("summary").filter({ hasText: "TEST0001" }).click();
    await page.getByLabel("Allocation amount").fill("5001");
    await button("Confirm allocation").click();
    await expect(page.getByText(/Check eligibility/)).toBeVisible();
    await page.getByLabel("Allocation amount").fill("5000");
    await page.getByLabel("Reviewer note").fill("First instalment");
    await button("Confirm allocation").click();
    await expect(page.getByText(/Outstanding across invoices/)).toContainText(
      "INR 6800",
    );
    await button("History").click();
    await expect(page.getByText("First instalment")).toBeVisible();
    await button("Refresh reconciliation").click();
    await expect(page.getByText("Version 2", { exact: true })).toBeVisible();
    await button("Open Silora AI").click();
    const prompt = page.getByLabel("Ask Silora", { exact: true });
    await prompt.fill("Why is INV-001 outstanding?");
    await prompt.press("Enter");
    await expect(page.locator(".ai-result")).toContainText("₹6,800");
    await expect(page.locator(".ai-source").first()).toBeVisible();
    await button("Minimize assistant").click();
    await expect(page.getByText("First instalment")).toBeVisible();
    await button("Records").click();
    await page.getByLabel("Filter records").fill("INV-001");
    await page
      .locator("summary")
      .filter({ hasText: "partially settled" })
      .click();
    await expect(page.getByText(/Original 11800/)).toBeVisible();
    test.setTimeout(140000);
    const completed = page.waitForResponse(
      (r) =>
        r.url().endsWith("/intelligence") && r.request().method() === "POST",
    );
    await button("Explore relationships").click({ timeout: 10000 });
    await page.getByLabel("From", { exact: true }).fill("2026-12-01");
    await page.getByLabel("Through", { exact: true }).fill("2026-12-31");
    await button("Analyse period").click({ timeout: 10000 });
    const graph = page.getByRole("group", {
      name: "Evidence relationship graph",
    });
    await expect(graph).toBeVisible();
    await button("Zoom in").click();
    await button("Fit graph").click();
    await button("Light graph").click();
    await expect(button("Dark graph")).toBeVisible();
    await graph.locator("circle[data-disc]").first().click({ timeout: 10000 });
    await expect(page.getByText(/Supporting records · [1-9]/)).toBeVisible();
    if (process.env.SILORA_GRAPH_DEMO === "1") {
      await page.setViewportSize({ width: 1440, height: 1000 });
      await page
        .locator(".atlas")
        .getByRole("button", { name: "Clear", exact: true })
        .click();
      await page.mouse.move(1, 1);
      await page
        .locator(".atlas")
        .screenshot({ path: "../../docs/architecture/graph-light.png" });
    }
    await button("Dark graph").click();
    page.once("dialog", (d) => d.accept());
    const download = page.waitForEvent("download");
    await button("Save PNG").click();
    expect((await download).suggestedFilename()).toBe(
      "silora-relationships.png",
    );
    const analysis = await (await completed).json();
    expect(JSON.stringify(analysis)).not.toContain("000000123456");
    expect(
      analysis.analysis.findings.some(
        (f: { rule: string }) => f.rule === "shared_account",
      ),
    ).toBeTruthy();
    await button("Investigation findings").click();
    await page
      .getByLabel("Review note", { exact: true })
      .fill("Inspect supplier records");
    await button("Defer").click();
    await expect(page.getByText(/deferred ·/)).toBeVisible();
    await button("Graph").click();
    const options = analysis.analysis.nodes.filter((n: { label: string }) =>
      n.label.startsWith("Synthetic "),
    );
    await page.getByLabel("Inspect node").selectOption(options[0].id);
    await page
      .getByLabel("Path destination")
      .selectOption(options[1].id, { timeout: 10000 });
    await button("Find confirmed path").click();
    await expect(
      page.getByText(/Synthetic . → Account .* → Synthetic ./),
    ).toBeVisible();
    if (process.env.SILORA_GRAPH_DEMO === "1") {
      await page
        .locator(".atlas")
        .screenshot({ path: "../../docs/architecture/graph-dark.png" });
    }
    await button("Open investigation notebook").click();
    await page
      .getByLabel("Objective", { exact: true })
      .fill("Check supplier connection");
    await page.getByLabel("Evidence subject").selectOption(options[0].id);
    await page
      .getByRole("combobox", { name: "Connect to", exact: true })
      .selectOption(options[1].id, { timeout: 10000 });
    await button("Show the confirmed relationship path").click();
    await button("Investigate").click();
    await expect(page.getByText(/documented association/)).toHaveCount(2);
    await button("Why was this supplier flagged?").click();
    await button("Investigate").click();
    await expect(
      page
        .locator(".notebook-claim")
        .filter({ hasText: "shared account" })
        .first(),
    ).toBeVisible();
    await expect(
      page.getByText(/Request account ownership evidence/),
    ).toBeVisible();
    await page.locator(".notebook article a").first().click();
    await page
      .locator(".notebook article")
      .first()
      .getByText("Inspect evidence")
      .first()
      .click();
    await expect(
      page
        .locator(".notebook article")
        .first()
        .getByRole("button", { name: "Open original and fields" })
        .first(),
    ).toBeVisible();
    await page.setViewportSize({ width: 1340, height: 960 });
    await page
      .locator(".notebook article")
      .first()
      .screenshot({ path: "../../docs/architecture/investigation-answer.png" });
    await page
      .getByLabel("Investigation note")
      .fill("Request account confirmation");
    await button("Save note").click();
    await expect(
      page.getByText("Reviewer note · Request account confirmation"),
    ).toBeVisible();
    await button("Hide notebook").click();
    await button("Open investigation notebook").click();
    await expect(
      page.getByLabel("Investigation history").locator("option"),
    ).toHaveCount(2);
    await page.getByLabel("Investigation history").selectOption({ index: 1 });
    await expect(
      page.getByText("Reviewer note · Request account confirmation"),
    ).toBeVisible();
    await button("Generate report").click();
    const reportDownload = page.waitForEvent("download");
    await button("Export private report").click();
    const exported = readFileSync(
      (await (await reportDownload).path())!,
      "utf8",
    );
    expect(exported).toContain("Request account confirmation");
    expect(exported).toContain("documented association");
    expect(exported).toContain("shared account");
    expect(exported).toContain("reviewer deferred");
    expect(exported).not.toContain("000000123456");
    await button("Hide notebook").click();
    if (process.env.SILORA_GRAPH_DEMO === "1") {
      const fixture = JSON.parse(
        readFileSync(
          join(dirname(process.env.SILORA_INVOICE_FIXTURE!), "graph.json"),
          "utf8",
        ),
      );
      await page.route("**/cases/*/intelligence", async (route) => {
        if (route.request().method() !== "POST") return route.continue();
        return route.fulfill({
          json: {
            ...analysis,
            id: randomUUID(),
            analysis: fixture,
            decisions: [],
          },
          headers: { "access-control-allow-origin": "http://127.0.0.1:3301" },
        });
      });
      await button("Analyse period").click({ timeout: 10000 });
      await expect(graph.locator("g[data-node]")).toHaveCount(
        fixture.nodes.length,
      );
      await page.mouse.move(1, 1);
      await page
        .locator(".atlas")
        .screenshot({ path: "../../docs/architecture/graph-dense.png" });
      await button("Full screen").click();
      await expect(page.locator(".atlas:fullscreen")).toBeVisible();
      await button("Full screen").click();
    }
  });
  test("native evidence journey", async ({ page }) => {
    test.setTimeout(150000);
    const actor = "10000000-0000-4000-8000-000000000001";
    await page.goto("/login");
    await page.getByRole("button", { name: "Continue with Google" }).click();
    await openEmptyBusiness(page);
    await page.goto("/cases/" + actor);
    await page
      .getByLabel("Original file")
      .setInputFiles(process.env.SILORA_INVOICE_FIXTURE!);
    await page.getByRole("button", { name: "Upload original" }).click();
    const row = page
      .locator("article.file-row")
      .filter({ hasText: "mixed.pdf" });
    await expect(row.getByText("Process document")).toBeVisible({
      timeout: 20000,
    });
    await row.getByText("Process document").click();
    await row.getByText(/Review invoice/).click({ timeout: 65000 });
    const dialog = page.getByRole("dialog");
    await dialog.getByRole("button", { name: "Privacy", exact: true }).click();
    await expect(dialog.getByText("Sensitive information")).toBeVisible();
    await expect(dialog.locator(".privacy-preview")).not.toContainText(
      "INV-225",
    );
    await expect(dialog.locator("iframe")).toHaveCount(0);
    await dialog.getByRole("button", { name: "Standardization" }).click();
    await expect(dialog.getByText("Canonical values")).toBeVisible();
    await expect(dialog.getByText(/INV-225 · valid/)).toBeVisible();
    await dialog
      .getByRole("button", { name: "Extraction", exact: true })
      .click();
    await dialog
      .locator(".fact")
      .filter({ hasText: "INV-225" })
      .getByText("Correct")
      .click();
    await dialog.getByRole("textbox").fill("INV-225-A");
    await dialog.getByText("Save correction").click();
    await expect(dialog.locator(".human")).toHaveText("INV-225-A");
    await dialog.getByText("Confirm extraction").click();
    await expect(dialog.getByText(/#2 · confirmed/)).toBeVisible();
    await dialog.getByRole("button", { name: "Close review" }).click();
    await page.getByRole("button", { name: "Review transactions" }).click();
    await expect(page.getByText(/Evidence changed/)).toBeVisible();
    await page
      .getByRole("button", { name: "Close review", exact: true })
      .click();
    await row.getByText("Process again").click();
    await row.getByText(/Review invoice · v2/).click({ timeout: 65000 });
    await dialog
      .getByLabel("Extraction version")
      .selectOption({ label: "Version 1" });
    await expect(dialog.locator(".human")).toHaveText("INV-225-A");
    await expect(dialog.getByText("Read-only extraction")).toBeVisible();
  });
}

test("populated business stays selected and separate across two accounts", async ({
  browser,
}) => {
  const first = await browser.newPage(),
    second = await browser.newPage();
  try {
    for (const [page, email] of [
      [first, user.email],
      [second, "second@example.invalid"],
    ] as const) {
      await page.goto("/login");
      await page.getByLabel("Email").fill(email);
      await page.getByLabel("Password").fill(randomUUID());
      await page.getByRole("button", { name: "Log in", exact: true }).click();
    }
    await expect(first.getByText("₹4,90,000", { exact: true })).toBeVisible();
    await expect(second.getByText("Private second invoice")).toBeVisible();
    await expect(second.getByText("₹4,90,000", { exact: true })).toHaveCount(0);
    await expect(first.getByLabel("Switch workspace")).not.toContainText(
      "Second business",
    );
    await expect(second.getByLabel("Switch workspace")).not.toContainText(
      "Fictional business",
    );
    await second.getByLabel("Switch workspace").selectOption("sahya");
    await expect(second.getByText("₹4,90,000", { exact: true })).toBeVisible();
    await expect(second.getByText("Private second invoice")).toHaveCount(0);
    await first.getByLabel("Profile menu").click();
    await first.getByRole("button", { name: "Log out" }).click();
    await expect(first).toHaveURL(/\/login$/);
    await first.getByRole("button", { name: "Continue with Google" }).click();
    await expect(first.getByText("₹4,90,000", { exact: true })).toBeVisible();
    await expect(first.locator('option[value="sahya"]')).toHaveCount(1);
    await expect(first.locator(".exposure")).toHaveCount(6);
  } finally {
    await first.close();
    await second.close();
  }
});
test("anonymous access cannot fetch the ledger or question its assistant", async ({
  page,
  request,
}) => {
  await page.goto("/explore");
  await expect(page).toHaveURL(/\/login/);
  expect(
    (
      await request.post("/explore/assistant", {
        data: { question: "Why is INV-241 outstanding?" },
      })
    ).status(),
  ).toBe(401);
});
