import { defineConfig, devices } from "@playwright/test";

/**
 * E2E contro l'app locale: Vite su 127.0.0.1:5173 (proxy verso il backend su
 * 127.0.0.1:8000) e backend avviato a mano con APP_ENV=local, LLM_PROVIDER=fake
 * e il sink SMTP. Nessun workflow CI: `npm run e2e` è un comando manuale.
 *
 * Prerequisiti completi in frontend/README.md, sezione "Test end-to-end".
 */
const baseURL = process.env.E2E_BASE_URL ?? "http://127.0.0.1:5173";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  reporter: [["list"], ["html", { open: "never", outputFolder: "e2e/report" }]],
  timeout: 120_000,
  expect: { timeout: 20_000 },
  use: {
    baseURL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "off",
    acceptDownloads: true,
    locale: "it-IT",
    timezoneId: "Europe/Rome",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 900 } },
    },
  ],
  // Il dev server si può lasciare già acceso: in quel caso Playwright riusa.
  webServer: process.env.E2E_NO_WEB_SERVER
    ? undefined
    : {
        command: "npm run dev -- --host 127.0.0.1 --port 5173",
        url: baseURL,
        reuseExistingServer: true,
        timeout: 120_000,
      },
});
