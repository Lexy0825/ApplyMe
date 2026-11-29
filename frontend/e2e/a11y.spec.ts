import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { signIn } from "./support";

const MOBILE = { width: 360, height: 800 };

/** Solo serious e critical bloccano: gli avvisi minori restano visibili nel report. */
async function expectNoBlockingViolations(page: Page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  const blocking = results.violations.filter(
    (violation) => violation.impact === "serious" || violation.impact === "critical",
  );
  expect(
    blocking.map((violation) => `${violation.id}: ${violation.nodes.length} nodi`),
  ).toEqual([]);
}

test.describe("accessibilità e 360 px", () => {
  test("landing", async ({ page }) => {
    await page.setViewportSize(MOBILE);
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expectNoBlockingViolations(page);
    await page.screenshot({ path: "e2e/screenshots/landing-360.png", fullPage: true });
  });

  test("accesso", async ({ page }) => {
    await page.setViewportSize(MOBILE);
    await page.goto("/accedi");
    await expect(page.getByTestId("login-form")).toBeVisible();
    await expectNoBlockingViolations(page);
    await page.screenshot({ path: "e2e/screenshots/login-360.png", fullPage: true });
  });

  test("ricerca", async ({ page }) => {
    await page.setViewportSize(MOBILE);
    await signIn(page);
    await page.goto("/ricerca");
    await expect(page.getByTestId("search-submit")).toBeVisible({ timeout: 60_000 });
    await expectNoBlockingViolations(page);
    await page.screenshot({ path: "e2e/screenshots/ricerca-360.png", fullPage: true });
  });
});
