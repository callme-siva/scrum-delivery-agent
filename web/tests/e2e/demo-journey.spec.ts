import { test, expect } from "@playwright/test";

// Offline demo journey: scenario select -> run -> trace -> review -> finalize -> audit.

test.describe("Ops Room offline journey", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/");
  });

  test("loads the snapshot with working days and the tool-computed p85", async ({ page }) => {
    await expect(page).toHaveTitle(/Scrum Delivery Agent/);
    await expect(page.getByTestId("sprint-day")).toContainText("Day 6 of 10");
    await expect(page.getByText("10 days", { exact: true })).toBeVisible(); // find_aging_items threshold for Nexus Bank
    await expect(page.getByTestId("offline-stats")).toHaveText("No AI call made (offline demo)");
  });

  test("scenario select changes the loaded data", async ({ page }) => {
    const select = page.getByTestId("scenario-select");
    await select.selectOption("healthy-sprint");
    await expect(select).toHaveValue("healthy-sprint");
    await expect(page.getByText("Refactor notification pipeline and telemetry events")).toBeVisible();
    await select.selectOption("apex-fintech");
    await expect(page.getByText("Deploy real-time risk engine v2 to production")).toBeVisible();
  });

  test("run streams the trace, disables the button, and produces a draft brief", async ({ page }) => {
    const run = page.getByTestId("run-button");
    await run.click();
    await expect(run).toBeDisabled();
    await expect(page.getByTestId("brief-item").first()).toBeVisible({ timeout: 15000 });
    await expect(run).toBeEnabled();
    expect(await page.getByTestId("trace-step").count()).toBeGreaterThan(3);
  });

  test("approve, reject and finalize writes the audit trail", async ({ page }) => {
    await page.getByTestId("run-button").click();
    const items = page.getByTestId("brief-item");
    await expect(items.first()).toBeVisible({ timeout: 15000 });
    await items.nth(0).getByTestId("approve-btn").click();
    const count = await items.count();
    if (count > 1) await items.nth(1).getByTestId("reject-btn").click();
    await page.getByRole("button", { name: /Finalize Decisions/ }).click();
    await expect(page.getByTestId("audit-entry")).toHaveCount(Math.min(count, 2));
  });

  test("an edit that cites an unknown ticket is blocked", async ({ page }) => {
    await page.getByTestId("run-button").click();
    await expect(page.getByTestId("brief-item").first()).toBeVisible({ timeout: 15000 });
    await page.getByTestId("edit-btn").first().click();
    await page.locator("textarea").fill("Can we check ZZ-999 today? It is definitely the root cause.");
    await page.getByRole("button", { name: "Save Edit" }).click();
    await expect(page.getByTestId("edit-error-banner")).toBeVisible();
  });

  test("evidence chip opens the drawer with the tool output", async ({ page }) => {
    await page.getByTestId("run-button").click();
    await expect(page.getByTestId("brief-item").first()).toBeVisible({ timeout: 15000 });
    await page.getByTestId("evidence-chip").first().click();
    await expect(page.getByTestId("why-drawer")).toBeVisible();
  });

  test("API key stays in memory: header shows live, nothing is stored", async ({ page }) => {
    await page.getByTestId("api-key-button").click();
    await page.getByTestId("api-key-input").fill("gsk_test_key_never_stored_123");
    await page.getByTestId("api-key-save").click();
    await expect(page.getByTestId("api-key-button")).toHaveAttribute("data-key-status", "live");
    const stored = await page.evaluate(() => JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage }) + document.cookie);
    expect(stored).not.toContain("gsk_test_key_never_stored_123");
  });

  test("a healthy sprint says that nothing was found", async ({ page }) => {
    await page.getByTestId("scenario-select").selectOption("healthy-sprint");
    await expect(page.getByText("Refactor notification pipeline and telemetry events")).toBeVisible();
    await page.getByTestId("run-button").click();
    await expect(page.getByText("The checks found no delivery risk today.")).toBeVisible({ timeout: 15000 });
  });

  test("changing the scenario during a run stops that run", async ({ page }) => {
    await page.getByTestId("run-button").click();
    await expect(page.getByTestId("trace-step").first()).toBeVisible();
    await page.getByTestId("scenario-select").selectOption("apex-fintech");
    await expect(page.getByText("Deploy real-time risk engine v2 to production")).toBeVisible();
    await page.waitForTimeout(2500); // longer than the rest of the first run would take
    await expect(page.getByTestId("trace-step")).toHaveCount(0);
    await expect(page.getByTestId("brief-item")).toHaveCount(0);
  });

  test("decisions are locked after finalizing", async ({ page }) => {
    await page.getByTestId("run-button").click();
    await expect(page.getByTestId("brief-item").first()).toBeVisible({ timeout: 15000 });
    await page.getByTestId("approve-btn").first().click();
    await page.getByRole("button", { name: /Finalize Decisions/ }).click();
    await expect(page.getByText("not saved")).toBeVisible();
    await expect(page.getByTestId("reject-btn").first()).toBeDisabled();
  });
});
