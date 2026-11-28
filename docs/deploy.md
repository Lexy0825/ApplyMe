# Deploy

Gli artefatti stanno in `deploy/`: tre immagini (backend, servizio PDF, frontend
statico su nginx) e un `docker-compose.yml` che le lega su una rete privata.
nginx serve la SPA e fa da proxy same-origin per `/api` e `/v1`, così la CSP del
sito può restare `connect-src 'self'` e il browser non chiama mai il backend su
un'altra origine.

## 1. Preparare i valori

```bash
cp deploy/.env.deploy.example deploy/.env
$EDITOR deploy/.env
```

Minimo indispensabile:

| Variabile | Serve per |
| --- | --- |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET` | autenticazione, database, storage |
| `PDF_AGENT_TOKEN` | segreto condiviso backend ↔ servizio PDF |
| `BACKEND_CORS_ORIGINS` | dominio pubblico del sito |
| `SMTP_*`, `MAIL_FROM` | invio delle candidature (senza, la pagina Lettera risponde `email_not_configured`) |
| `GROQ_API_KEY` | tailoring, lettere, estrazione profilo |

Le variabili `VITE_*` non vanno nel `.env` del backend: sono argomenti di build
del frontend e il compose le passa da `SUPABASE_URL`, `SUPABASE_ANON_KEY` e
`VITE_BUSINESS_PORTAL_URL`. La anon key è pubblica, la sicurezza sta nelle
policy RLS.

## 2. Applicare le migrazioni

Il deploy non applica lo schema da solo:

```bash
cd backend
DATABASE_URL="postgresql://postgres:<password>@db.<ref>.supabase.co:5432/postgres" \
  .venv/Scripts/python.exe scripts/apply_migrations.py
```

Le migrazioni sono idempotenti e tracciate in `public.schema_migrations`. La
`0012` è obbligatoria: senza, ogni ricerca che include una fonte italiana
fallisce perché `jobs.source_id` è una foreign key verso `public.sources`.

## 3. Avviare

```bash
docker compose -f deploy/docker-compose.yml --env-file deploy/.env up -d --build
docker compose -f deploy/docker-compose.yml ps
curl -fsS http://127.0.0.1:8080/healthz
```

Il backend espone `/health`, che elenca le dipendenze mancanti
(`supabase`, `supabase_service_role`, `auth`, `llm`, `pdf_agent`, `sources`):
è il primo posto da guardare se qualcosa non funziona.

## 4. TLS e dominio

Il compose pubblica solo nginx su `HTTP_PORT` (default 8080). Davanti va un
terminatore TLS: Caddy (`caddy reverse_proxy 127.0.0.1:8080`), Traefik o il proxy
dell'hosting. Poi aggiorna `BACKEND_CORS_ORIGINS`, `AUTH_CONFIRM_REDIRECT_URL` e
`BUSINESS_PORTAL_URL` con l'URL pubblico, e ricostruisci il frontend se cambi
`VITE_BUSINESS_PORTAL_URL`.

Se il progetto Supabase usa un dominio custom, aggiungilo a `connect-src` in
`deploy/nginx.conf` e in `frontend/vite.config.ts`.

## 5. Email transazionale

Con SMTP già configurato basta una casella; per la deliverability serve un
dominio verificato. Resend espone un endpoint SMTP, quindi non si tocca codice:

```dotenv
SMTP_HOST=smtp.resend.com
SMTP_PORT=465
SMTP_SECURITY=ssl
SMTP_USERNAME=resend
SMTP_PASSWORD=<API key>
MAIL_FROM=candidature@tuodominio.it
```

Pubblica nel DNS del dominio le voci SPF, DKIM e DMARC che il provider mostra
nella console: senza DKIM le candidature finiscono in spam.

## 6. Verifica dopo il deploy

1. `GET /health` → tutte le dipendenze `true` tranne quelle volutamente spente.
2. Landing e `/accedi` si caricano; i file `.js` e `.css` hanno content-type
   corretto.
3. Login con un account di test, poi una ricerca: gli annunci arrivano.
4. `GET /api/jobs/{id}/contact` restituisce un'email o un link di candidatura.
5. Export PDF del CV: `POST /v1/cv/versions/{id}/render` → `application/pdf`.
6. Invio candidatura con SMTP configurato: arriva una mail con due PDF.

## Cosa non è coperto

- **Nessuna CI**: build e test restano manuali (`pytest`, `ruff`, `npm run
  typecheck`, `npm run build`).
- **Nessun backup automatico** del database: impostalo dal pannello Supabase.
- **Portale aziende** (`ApplyMeForBuisness`) non è incluso in questo compose:
  ha un proprio frontend e schema, va deployato a parte.
- **Le immagini non sono state costruite** in questo ambiente (Docker non è
  installato sulla macchina di sviluppo): i Dockerfile sono verificati a mano,
  non da un `docker build`.

## Rate limit, quote e stato di processo

I limiti per utente (`search`, `llm`, `upload`, `send`, `feedback`) e quelli
pubblici (login, waitlist) usano `SlidingWindowLimiter`, che tiene le finestre
**in memoria nel processo**:

- con **un solo worker** (il default di `uvicorn` e di `deploy/`) il limite è
  esatto;
- con più worker o più repliche ogni processo ha il proprio contatore, quindi il
  limite effettivo è `limite × processi`. Per scalare orizzontalmente va spostato
  in DB/Redis (una riga per utente e finestra) o in un rate limiter di frontiera.

Le **quote** (`usage_events` + `consume_quota`) sono invece nel database e
valgono globalmente qualunque sia il numero di processi. Richiedono la migrazione
`0016_usage_quota.sql`: senza, le rotte costose rispondono `503
quota_unavailable` (fail-closed) invece di lavorare gratis.

`APP_ENV` è obbligatorio: se manca, l'avvio fallisce. `/docs` e `/openapi.json`
esistono solo con `APP_ENV=local`; in produzione l'avvio elenca in un unico errore
tutte le variabili mancanti o non distinte (CAPTCHA e pending signup non possono
riusare la service role key).

## Test RLS e concorrenza (`tests_integration`)

La suite locale usa un doppio in memoria: RLS e `consume_quota` veri si provano
solo su Postgres. Con Supabase locale:

```bash
supabase start                       # applica supabase/migrations
cd backend
DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres \
  uv run --extra dev --extra integration pytest tests_integration -m integration
```

Senza `DATABASE_URL` i test sono **saltati** (`pytest` non li raccoglie
comunque: `testpaths` resta `tests_local`). Due utenti reali vengono creati in
`auth.users`; per ogni tabella utente si verifica che B legga 0 righe e non possa
aggiornarle né cancellarle. Il test di concorrenza lancia due transazioni su
`consume_quota` a limite-1 e si aspetta un solo `allowed = true`.
