import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

async function blockingViolations(page: import("@playwright/test").Page) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  return results.violations
    .filter((v) => v.impact === "critical" || v.impact === "serious")
    .map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

for (const theme of ["light", "dark"] as const) {
  test(`brief after a run has no serious axe violations (${theme})`, async ({ page }) => {
    await page.goto("/");
    await page.getByTestId(`theme-${theme}`).click();
    await page.getByTestId("run-button").click();
    await expect(page.getByTestId("brief-item").first()).toBeVisible({ timeout: 15000 });
    expect(await blockingViolations(page)).toEqual([]);
  });
}

test("key dialog has no serious axe violations", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("api-key-button").click();
  await expect(page.getByTestId("api-key-input")).toBeVisible();
  expect(await blockingViolations(page)).toEqual([]);
});
