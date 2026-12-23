import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

// Header controls: theme, text size, help; persisted; usable at 375 px at the largest size.

test("theme and text size persist across reloads", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("theme-light").click();
  await page.getByTestId("text-size-lg").click();
  await page.reload();
  await expect(page.locator("html")).not.toHaveClass(/dark/);
  await expect(page.locator("html")).toHaveAttribute("data-text-size", "lg");
  await expect(page.getByTestId("theme-light")).toHaveAttribute("aria-pressed", "true");

  await page.getByTestId("theme-dark").click();
  await expect(page.locator("html")).toHaveClass(/dark/);
});

test("? opens help, Escape closes it", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("?");
  await expect(page.getByTestId("help-dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("help-dialog")).toBeHidden();
});

test("every header control fits at 375 px with large text", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  await page.getByTestId("text-size-lg").click();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
  for (const button of await page.getByTestId("app-header").getByRole("button").all()) {
    const box = await button.boundingBox();
    expect(box).not.toBeNull();
    expect(box!.x).toBeGreaterThanOrEqual(0);
    expect(box!.x + box!.width).toBeLessThanOrEqual(375);
    expect(box!.height).toBeGreaterThanOrEqual(24); // WCAG 2.2 target size (minimum)
  }
});

for (const theme of ["light", "dark"] as const) {
  test(`axe: no serious violations in ${theme} theme`, async ({ page }) => {
    await page.goto("/");
    await page.getByTestId(`theme-${theme}`).click();
    const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
    const blocking = results.violations.filter((v) => v.impact === "critical" || v.impact === "serious");
    expect(blocking.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
  });
}
