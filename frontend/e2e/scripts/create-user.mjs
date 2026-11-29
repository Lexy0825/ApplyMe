#!/usr/bin/env node
/**
 * Crea (o riallinea) l'utente di test già confermato usato dai test e2e.
 *
 * Perché uno script e non la registrazione vera: la registrazione richiede il
 * clic sul link inviato per email, che da un test non possiamo ricevere. Qui
 * l'utente nasce confermato tramite l'API admin di Supabase.
 *
 * Uso:
 *   SUPABASE_URL=https://xxx.supabase.co \
 *   SUPABASE_SERVICE_ROLE_KEY=... \
 *   node e2e/scripts/create-user.mjs
 *
 * Variabili facoltative: E2E_EMAIL, E2E_PASSWORD.
 */

const SUPABASE_URL = (process.env.SUPABASE_URL ?? "").replace(/\/$/, "");
const SERVICE_KEY = process.env.SUPABASE_SERVICE_ROLE_KEY ?? "";
const EMAIL = process.env.E2E_EMAIL ?? "e2e@applyme.test";
const PASSWORD = process.env.E2E_PASSWORD ?? "applyme-e2e-password";

if (!SUPABASE_URL || !SERVICE_KEY) {
  console.error("Servono SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY nell'ambiente.");
  process.exit(1);
}

async function api(path, init = {}) {
  const response = await fetch(`${SUPABASE_URL}/auth/v1${path}`, {
    ...init,
    headers: {
      apikey: SERVICE_KEY,
      Authorization: `Bearer ${SERVICE_KEY}`,
      "Content-Type": "application/json",
      ...(init.headers ?? {}),
    },
  });
  const text = await response.text();
  const body = text ? JSON.parse(text) : null;
  if (!response.ok) {
    throw new Error(`${init.method ?? "GET"} ${path} → ${response.status}: ${text}`);
  }
  return body;
}

async function findUser() {
  const page = await api("/admin/users?page=1&per_page=200");
  const users = Array.isArray(page?.users) ? page.users : [];
  return users.find((user) => String(user.email).toLowerCase() === EMAIL.toLowerCase()) ?? null;
}

const existing = await findUser();

if (existing) {
  await api(`/admin/users/${existing.id}`, {
    method: "PUT",
    body: JSON.stringify({
      password: PASSWORD,
      email_confirm: true,
      user_metadata: { full_name: "Utente E2E" },
    }),
  });
  console.log(`Utente e2e aggiornato: ${EMAIL} (${existing.id})`);
} else {
  const created = await api("/admin/users", {
    method: "POST",
    body: JSON.stringify({
      email: EMAIL,
      password: PASSWORD,
      email_confirm: true,
      user_metadata: { full_name: "Utente E2E" },
    }),
  });
  console.log(`Utente e2e creato: ${EMAIL} (${created.id})`);
}
