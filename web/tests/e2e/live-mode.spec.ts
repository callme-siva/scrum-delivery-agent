import { test, expect, type Page } from "@playwright/test";

// The agent server is replaced by fixed answers, so these tests need no key and no model.
const API = "http://localhost:8042";
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*" };

const item = {
  title: "NX-201 is blocked",
  why_it_matters: "Other work waits for it.",
  evidence: ["find_blocked_items#1"],
  item_refs: ["NX-201"],
  suggested_conversation: "What would help to unblock NX-201?",
  owner_role: "scrum_master",
  urgency: "high",
  provenance: "CALCULATED",
};

const run = {
  status: "awaiting_approval",
  trace: [{ node: "planner", output_summary: "Selected tools", status: "success" }],
  tool_outputs: { "find_blocked_items#1": [{ id: "NX-201", reason: "vendor" }] },
  draft_brief: { items: [item] },
  missing_findings: [{ tool: "find_aging_items", item_ids: ["NX-110"], kind: "aging" }],
};

async function useOllama(page: Page) {
  await page.goto("/");
  await page.getByTestId("api-key-button").click();
  await page.getByLabel("Provider").selectOption("ollama");
  await page.getByTestId("api-key-save").click();
}

test("live run sends the note, shows what is missing and saves decisions on the server", async ({ page }) => {
  const sent: { url: string; body: Record<string, unknown> }[] = [];
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    if (request.method() === "OPTIONS") return route.fulfill({ status: 200, headers: CORS });
    if (request.method() === "POST") sent.push({ url: request.url(), body: request.postDataJSON() });
    const created = request.url().endsWith("/runs");
    await route.fulfill({ status: created ? 201 : 200, headers: CORS, json: created ? { run_id: "run-1" } : run });
  });
  await useOllama(page);
  await page.getByLabel("Extra stand-up note").fill("Waiting on the vendor");
  await page.getByTestId("run-button").click();

  await expect(page.getByTestId("brief-item")).toHaveCount(1);
  await expect(page.getByTestId("missing-findings")).toContainText("NX-110");
  expect(sent[0]?.body).toMatchObject({ mode: "live", standup_note: "Waiting on the vendor" });

  await page.getByTestId("approve-btn").click();
  await page.getByRole("button", { name: /Finalize Decisions/ }).click();
  await expect(page.getByText("Saved on the server with this run.")).toBeVisible();
  expect(sent[1]).toEqual({ url: `${API}/runs/run-1/decisions`, body: { decisions: { "0": { action: "approve" } } } });
});

test("a server error is explained and nothing is shown as final", async ({ page }) => {
  await page.route(`${API}/**`, (route) =>
    route.request().method() === "OPTIONS"
      ? route.fulfill({ status: 200, headers: CORS })
      : route.fulfill({ status: 422, headers: CORS, json: { code: "error.provider_unavailable", params: { provider: "ollama" } } }),
  );
  await useOllama(page);
  await page.getByTestId("run-button").click();
  await expect(page.getByTestId("live-error")).toContainText("ollama could not be reached");
  await expect(page.getByTestId("run-button")).toBeEnabled();
});

test("changing the provider clears the key", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("api-key-button").click();
  await page.getByTestId("api-key-input").fill("gsk_test_key_123");
  await page.getByLabel("Provider").selectOption("openai");
  await expect(page.getByTestId("api-key-input")).toHaveValue("");
});
