# Deploy su Vercel

ApplyMe si deploya come **un solo progetto Vercel con tre servizi**, definiti nel
`vercel.json` della radice. I due backend non sono più processi separati: il
router business è montato in `app.main:app`.

> **Piano.** I servizi sono in Beta e disponibili su tutti i piani. Su Hobby il
> massimo `maxDuration` con Fluid compute è **300 s**, che è quello che serve
> qui: il piano Pro non è richiesto per il timeout. Su Hobby non si può però
> collegare un progetto a un repository di una Git organization.

## I tre servizi

| Servizio | Root | Cosa serve | Path pubblici |
| --- | --- | --- | --- |
| `web` | `frontend` | build Vite, SPA con fallback interno | `/` |
| `portal` | `ApplyMeForBuisness/frontend` | build Vite con `base: "/portal/"` | `/portal`, `/portal/*` |
| `api` | `backend` | FastAPI, entrypoint `app.main:app` | `/api/*`, `/v1/*`, `/business/*`, `/health`, `/docs`, `/openapi.json` |

Un servizio è **interno per default**: senza una rewrite top-level che lo
esponga non riceve traffico. Le rewrite sono la superficie pubblica, e sono
ordinate: la prima che combacia vince.

| Rewrite | Destinazione | Perché |
| --- | --- | --- |
| `/health` | `api` | health check dell'API |
| `/docs`, `/openapi.json` | `api` | documentazione interattiva (solo con `DEMO_MODE`) |
| `/business/(.*)` | `api` | include `/business/v1/*`, `/business/docs` |
| `/v1/(.*)`, `/api/(.*)` | `api` | API consumer e superficie di compatibilità |
| `/portal/assets/(.*)` | `portal` | il build del portale ha `base: "/portal/"` |
| `/portal`, `/portal/(.*)` | `portal` | SPA del portale |
| `/(.*)` | `web` | catch-all: deve restare **ultima** |

## Configurazione dentro il servizio, non in un file annidato

Con `services` presente, Vercel legge la configurazione del servizio
**dall'oggetto del servizio** nel `vercel.json` della radice: `root`,
`framework`, `runtime`, `entrypoint`, `buildCommand`, `outputDirectory`,
`functions`, `rewrites`, `headers`, `redirects`, `routes`, `cleanUrls`,
`trailingSlash`. Le chiavi di build e runtime (`functions`, `buildCommand`,
`framework`, `outputDirectory`) **non sono valide a livello top-level**, perché
il loro proprietario sarebbe ambiguo fra i servizi.

Un `vercel.json` dentro la root del servizio non è documentato come letto e non
esiste una regola di precedenza: va considerato **non considerato**. Per questo:

- `backend/vercel.json` resta nel repo solo per il deploy a progetto singolo
  (Cloud Function legacy, test locali) e **non** è la fonte di verità di
  `maxDuration`;
- `frontend/vercel.json` resta per la stessa ragione: nel deploy a servizi gli
  header sono quelli del servizio `web`.

## Ordine di deploy

1. Progetto Supabase dell'ambiente (sviluppo o produzione).
2. Migrazioni `supabase/migrations/` **e** `ApplyMeForBuisness/supabase/migrations/`
   applicate fuori da Vercel (`backend/scripts/apply_migrations.py`).
3. Servizio `api` con tutte le variabili di ambiente (sotto).
4. Verifica `/health`: deve riportare `supabase`, `supabase_service_role`,
   `llm`, `pdf_agent` come dipendenze presenti, altrimenti il boot fallisce.
5. Verifica `/v1/...` dal consumer e `/business/v1/me` dal portale.
6. Solo dopo, il portale su `/portal`.

## Variabili d'ambiente

Si impostano **una volta per progetto** (Production e Preview separate): tutti i
servizi le ricevono.

### Obbligatorie in produzione e preview

Il boot è fail-fast: se manca una di queste, l'app non parte e `/health`
risponde `500`. È voluto — un deploy con un provider finto è peggio di un deploy
fallito.

| Variabile | Note |
| --- | --- |
| `APP_ENV` | `production` o `preview` |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` | progetto dell'ambiente |
| `AUTH_CONFIRM_REDIRECT_URL` | URL pubblico della web app, non loopback |
| `CAPTCHA_SECRET` | distinto dalla service role key |
| `AUTH_PENDING_SECRET` | distinto da entrambi |
| `PDF_AGENT_TOKEN` | servizio PDF separato |
| `GROQ_API_KEY` | provider reale: senza, il boot si interrompe |
| `BACKEND_CORS_ORIGINS` | include anche l'origine del portale |

### Facoltative

| Variabile | Note |
| --- | --- |
| `BUSINESS_ADMIN_EMAILS` | coda admin del portale (`/business/v1/admin/*`) |
| `SMTP_*`, `MAIL_FROM` | invio candidature e notifiche |
| `SOURCES_ENABLED`, `ADZUNA_*`, `JOOBLE_*`, `CAREERJET_*` | fonti annunci |
| `DEMO_MODE` | espone `/docs`, `/business/docs` e il reset demo |
| `DEMO_CONFIRM_PRODUCTION` | richiesto per `DEMO_MODE` in produzione |

### Frontend

| Variabile | Dove | Note |
| --- | --- | --- |
| `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` | entrambi i frontend | solo valori pubblici |
| `VITE_API_BASE_URL` | `web` | vuoto in produzione: usa le rewrite same-origin |
| `VITE_PORTAL_BASE` | `portal` | `"/portal/"` in build, `/` in sviluppo |

## Cosa rompe il deploy, in ordine di probabilità

1. **Configurazione incompleta**: `production_problems()` elenca in un solo
   messaggio tutto ciò che manca. Il deploy va a buon fine, la funzione risponde
   `500` finché le variabili non ci sono.
2. **`PDF_Agent` è un submodule**: Vercel non lo clona. Finché il servizio PDF
   non ha un URL pubblico, le rotte di render rispondono
   `503 pdf_agent_not_configured` — il resto dell'app funziona.
3. **Migrazioni non applicate**: le rotte che leggono tabelle mancanti
   rispondono `503 business_schema_missing`.
4. **`/portal` servito dall'app consumer**: se il build del portale non usa
   `base: "/portal/"`, gli asset finiscono su `/assets/...` e vengono presi dal
   servizio `web`. `vite.config.ts` lo imposta già in build.

## Verifica locale

```bash
# consumer
cd frontend && npm ci && npm run build

# portale (base /portal/ in build)
cd ApplyMeForBuisness/frontend && npm ci && npm run build

# API unita
cd backend && APP_ENV=local uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`vercel build` non viene eseguito in locale: il primo build reale è il deploy.
Se Vercel rifiuta `entrypoint` o `excludeFiles` per il servizio `api`, il
fallback è dichiarare `runtime` esplicitamente per il servizio.

## Firebase e Docker

`firebase.json`, `backend` come Cloud Function Python e `deploy/nginx.conf` con
`docker-compose` restano configurati come alternativa legacy a progetto singolo:
non vengono rimossi e non usano il `vercel.json` a servizi.
