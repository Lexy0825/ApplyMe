import { expect, type Page } from "@playwright/test";

export const TEST_EMAIL = process.env.E2E_EMAIL ?? "e2e@applyme.test";
export const TEST_PASSWORD = process.env.E2E_PASSWORD ?? "applyme-e2e-password";

/**
 * L'utente di prova è creato e già confermato da `e2e/scripts/create-user.mjs`:
 * la conferma via email non è automatizzabile senza una casella reale, quindi il
 * percorso parte dall'accesso con quell'utente invece che dalla registrazione.
 */
export async function signIn(page: Page): Promise<void> {
  await page.goto("/accedi");
  await expect(page.getByTestId("login-form")).toBeVisible();
  await page.getByTestId("login-email").fill(TEST_EMAIL);
  await page.getByLabel("Password").fill(TEST_PASSWORD);
  await page.getByTestId("login-submit").click();
  await expect(page).not.toHaveURL(/\/accedi$/, { timeout: 30_000 });
}
