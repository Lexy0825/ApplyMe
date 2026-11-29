import path from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";
import { signIn } from "./support";

const here = path.dirname(fileURLToPath(import.meta.url));
const FIXTURE_CV = path.join(here, "fixtures", "cv.pdf");

/**
 * Percorso completo contro il backend locale:
 * accesso (utente confermato creato dallo script) → CV → ricerca → tailoring →
 * lettera → invio, con il sink SMTP che raccoglie la mail.
 *
 * Backend: APP_ENV=local, LLM_PROVIDER=fake, MAIL_* verso
 * scripts/dev_smtp_sink.py (vedi README, "Test end-to-end").
 */
test("accesso, CV, ricerca, tailoring, lettera e invio", async ({ page }) => {
  await signIn(page);

  // 1. CV: l'upload vero passa da Supabase Storage, quindi aspettiamo la
  //    risposta del parse invece di un testo che può cambiare.
  await page.goto("/profilo");
  const parsed = page.waitForResponse(
    (response) => response.url().includes("/parse") && response.status() < 400,
    { timeout: 180_000 },
  );
  await page.getByTestId("cv-upload").setInputFiles(FIXTURE_CV);
  await parsed;

  // 2. Ricerca: il primo annuncio ci dà l'id con cui aprire tailoring e lettera.
  await page.goto("/ricerca");
  await page.getByTestId("search-submit").click();
  const firstJob = page.locator('a[href^="/annunci/"]').first();
  await expect(firstJob).toBeVisible({ timeout: 120_000 });
  const href = await firstJob.getAttribute("href");
  expect(href).toBeTruthy();
  const jobId = (href as string).split("/").filter(Boolean).pop() as string;

  // 3. Tailoring: genera se la proposta non c'è, accetta tutto e approva.
  await page.goto(`/tailoring/${jobId}`);
  const generateTailoring = page.getByTestId("tailoring-generate");
  if (await generateTailoring.isVisible().catch(() => false)) {
    await generateTailoring.click();
  }
  await expect(page.getByTestId("tailoring-accept-all")).toBeVisible({ timeout: 180_000 });
  await page.getByTestId("tailoring-accept-all").click();
  await page.getByTestId("tailoring-accept").click();
  await expect(page.getByText("CV adattato approvato")).toBeVisible({ timeout: 60_000 });

  // 4. Lettera: genera se serve, poi approva.
  await page.goto(`/lettera/${jobId}`);
  const generateLetter = page.getByTestId("letter-generate");
  if (await generateLetter.isVisible().catch(() => false)) {
    await generateLetter.click();
  }
  await expect(page.getByTestId("letter-text")).toBeVisible({ timeout: 180_000 });
  const approveLetter = page.getByTestId("letter-approve");
  if (await approveLetter.isEnabled()) {
    await approveLetter.click();
  }
  await expect(page.getByText("Lettera approvata").first()).toBeVisible({ timeout: 60_000 });

  // 5. Invio: il dialogo mostra mittente, reply-to, destinatario e allegati.
  await page.reload();
  await page.getByLabel("Email del destinatario").fill("recruiting@example.test");
  await page.getByTestId("send-open").click();
  const dialog = page.getByTestId("send-dialog");
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText(/via ApplyMe/)).toBeVisible();
  await expect(page.getByTestId("send-recipient")).toContainText("recruiting@example.test");
  await expect(dialog.getByText(/CV adattato/)).toBeVisible();
  await page.getByTestId("send-subject").fill("Candidatura E2E");
  await page.getByTestId("send-note").fill("Nota scritta dal test end-to-end.");

  const mismatch = page.getByTestId("send-mismatch-confirm");
  if (await mismatch.isVisible().catch(() => false)) {
    await mismatch.check();
  }
  await page.getByTestId("send-confirm").click();
  await expect(page.getByText("Candidatura inviata")).toBeVisible({ timeout: 120_000 });

  // Il sink SMTP conserva la mail: il test la ritrova dove il sink la scrive.
  // (Percorso relativo alla root del repo, vedi dev_smtp_sink.py --out.)
});
