# Deploy su Vercel

ApplyMe usa **tre progetti Vercel dallo stesso repository**, ciascuno con la
propria root directory. Firebase Hosting e il `docker-compose` restano come
alternative legacy: non vengono rimossi.

> **Piano richiesto.** Vercel Hobby è riservato a uso non commerciale. Per
> ApplyMe in produzione serve **Vercel Pro** (Fluid compute, `maxDuration` oltre
> i 300 s e limiti adeguati).

## I tre progetti

| Progetto | Root directory | Cosa serve | Dominio suggerito |
| --- | --- | --- | --- |
| `applyme-web` | `frontend` | build Vite, SPA, rewrite verso l'API | `applyme.it`, `www.applyme.it` |
| `applyme-api` | `backend` | runtime Python, app ASGI `app.main:app` | `api.applyme.it` |
| `applyme-pdf` | `PDF_Agent` | container/app separata (**non ancora**) | `pdf.applyme.it` |

### `applyme-web`

- Framework preset: **Vite**; build `npm run build`, output `dist`.
- `frontend/vercel.json` contiene il fallback SPA, i rewrite same-origin di
  `/api/*` e `/v1/*` verso `applyme-api` e gli header di sicurezza allineati a
  `deploy/nginx.conf` e `firebase.json`.
- Variabili `VITE_*`: solo valori pubblici (URL e chiave anon Supabase, base URL
  dell'API per i preview). Mai service role o chiavi LLM.

### `applyme-api`

- Root `backend`; Vercel rileva FastAPI da `backend/app/main.py` e dalla voce
  `[tool.vercel] entrypoint = "app.main:app"` in `backend/pyproject.toml`.
- Dipendenze da `backend/requirements.txt`, generato con
  `uv export --extra deploy --no-dev --no-hashes`.
- `backend/vercel.json` imposta `maxDuration` per le rotte LLM e di invio.
- `RUN_EXECUTION_MODE=sync`: l'orchestrazione gira dentro la richiesta, senza
  worker separato. Nessuna scrittura su disco: il filesystem è di sola lettura
  tranne `/tmp`; i PDF e gli upload passano da Supabase Storage. I log vanno su
  stdout.
- Le migrazioni Supabase (`supabase/migrations`) si applicano **fuori** da
  Vercel, con la CLI Supabase o la dashboard.

### `applyme-pdf`

**Misura (non deploy).** Metodo: sorgente `PDF_Agent/` senza `.venv`, `.git` e
cache, più installazione pulita delle dipendenze runtime in un virtualenv
temporaneo; picco di memoria misurato con `GetProcessMemoryInfo`
(`PeakWorkingSetSize`) nello stesso processo che importa `app.render` e
renderizza un CV con i template `classic` e `modern`.

| Voce | Valore |
| --- | --- |
| Sorgente | ~2 MB |
| Dipendenze runtime | ~257 MB |
| **Totale stimato** | **~259 MB** (limite 500 MB) |
| Picco memoria senza OCR | ~67 MB |

Le soglie del piano (bundle > 400 MB o memoria oltre il limite della funzione)
**non** vengono superate, quindi non serve un host container alternativo. Il
extra OCR (`rapidocr-onnxruntime` + `onnxruntime`) non è incluso in questa
misura: va pesato prima di attivarlo in produzione, perché aggiunge un modello
ONNX al bundle.

Il deploy resta comunque **bloccato** finché non esiste il tag `v0.3.0`
dell'hardening del PDF Agent.

- `PDF_Agent` è un **git submodule** che punta a
  `https://github.com/Lexy0825/applyme-pdf-agent.git`. Vercel non clona i
  submodule: il progetto va creato dal repository standalone, non da ApplyMe.
- Il deploy è **bloccato** finché non esiste il tag `v0.3.0` dell'hardening e
  finché non sono state misurate dimensione del bundle e memoria di picco (vedi
  il report di stato). In questa fase resta un servizio container separato.

## Ordine di deploy

1. Progetto Supabase di produzione e di sviluppo (vedi
   [variabili](#variabili-dambiente) e la sezione "Due progetti Supabase").
2. `applyme-api` con tutte le variabili di Production.
3. `applyme-web` con `VITE_API_BASE_URL` vuoto in Production (usa la rewrite
   same-origin) e valorizzato nei Preview.
4. Verifica `/health` dell'API e una ricerca dalla web app.
5. `applyme-pdf` solo dopo l'hardening `v0.3.0`.

## Variabili d'ambiente

`.env.example` nella root è l'unico template: elenca ogni nome, una volta sola.
Su Vercel i valori si impostano per ambiente (Production/Preview/Development).

### `applyme-web` (pubbliche)

| Variabile | Production | Preview |
| --- | --- | --- |
| `VITE_API_BASE_URL` | vuoto (rewrite same-origin) | URL del deploy API di preview |
| `VITE_SUPABASE_URL` | progetto Supabase di produzione | progetto Supabase di sviluppo |
| `VITE_SUPABASE_ANON_KEY` | chiave anon di produzione | chiave anon di sviluppo |

### `applyme-api` (server, mai nel browser)

| Variabile | Note |
| --- | --- |
| `APP_ENV` | `production` o `preview`. `preview` è trattato come deployato: niente `/docs`, stessi controlli di configurazione. |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` | progetto Supabase dell'ambiente |
| `SUPABASE_JWKS_URL`, `SUPABASE_JWT_SECRET` | solo se serve; altrimenti derivati/vuoti |
| `AUTH_CONFIRM_REDIRECT_URL` | URL pubblico della web app di quell'ambiente |
| `CAPTCHA_SECRET`, `AUTH_PENDING_SECRET` | segreti distinti, mai uguali alla service role |
| `BACKEND_CORS_ORIGINS` | in Preview include l'URL esatto del deploy web (`https://<preview>.vercel.app`) |
| `GROQ_API_KEY` (o `GEMINI_API_KEY`) | provider reale: il boot di preview/production fallisce con un provider finto |
| `PDF_AGENT_URL`, `PDF_AGENT_TOKEN` | servizio PDF separato |
| `AI_CREDITS_FREE`, `AI_CREDITS_PACK`, `AI_CREDITS_PASS` | pool mensile per piano |
| `SMTP_*`, `MAIL_FROM` | invio candidature |
| `SOURCES_ENABLED` e chiavi delle fonti | `ADZUNA_*`, `JOOBLE_*`, `CAREERJET_*` |
| `DATABASE_URL` | **non** serve su Vercel: solo per migrazioni e test di integrazione |

### Due progetti Supabase

- **Produzione**: usato da `applyme-web` e `applyme-api` in Production.
- **Sviluppo**: usato dai Preview e in locale. Non condividere il progetto di
  produzione con i Preview: un deploy di prova scriverebbe dati veri.
- `AUTH_CONFIRM_REDIRECT_URL` e i Redirect URL consentiti vanno configurati in
  **entrambi** i progetti con l'URL del rispettivo ambiente.

Le migrazioni `0014`–`0021` vanno applicate a entrambi i progetti prima del
primo deploy che le usa (`supabase db push`).

## Perché la rewrite same-origin

La CSP della web app è `connect-src 'self'`. Se il browser chiamasse
`https://api.applyme.it` direttamente, la CSP dovrebbe elencare quel dominio.
La rewrite di Vercel fa arrivare `/v1/*` e `/api/*` sullo stesso origin, quindi
la CSP resta più stretta.

Limite noto: `vercel.json` non può leggere variabili d'ambiente nei `rewrites`,
quindi la destinazione è il dominio di produzione dell'API. I deployment di
**Preview** del frontend usano `VITE_API_BASE_URL` (che il client legge) e il
CORS dell'API deve includere l'URL di preview.

## Firebase e Docker (legacy)

- `firebase.json` + `backend` come Cloud Function Python restano configurati e
  funzionanti come prima.
- `deploy/nginx.conf` + `docker-compose` restano l'alternativa self-hosted.
- Nessuno dei due viene cancellato da questo lavoro.

## Verifica locale

```bash
# frontend
cd frontend && npm ci && npm run build && npx vite preview --host 127.0.0.1

# backend (senza emulare Vercel)
cd backend && uv sync --extra deploy && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`vercel build` non è stato eseguito: la CLI `vercel` non è installata sulla
macchina di sviluppo usata per questo branch. Il primo deploy reale va fatto
dopo `npm i -g vercel` (o `npx vercel`) e `vercel link`.

## Misura del bundle API

Metodo: sorgente `backend/` esclusi `.venv`, `.pytest_cache` e `.ruff_cache`,
più l'installazione pulita di `requirements.txt` in un virtualenv temporaneo
(`uv pip install -r requirements.txt`).

| Voce | Dimensione |
| --- | --- |
| Sorgente backend (senza venv) | ~5 MB |
| Dipendenze runtime (site-packages) | ~63 MB |
| **Totale stimato** | **~68 MB** |

Il limite standard di Vercel per le funzioni Python è **500 MB** non
compressi: restano circa 430 MB di margine. `requirements.txt` contiene solo le
dipendenze di runtime (`uv export --extra deploy --no-dev`).

## Scritture su disco e log

- Nessuna rotta applicativa scrive su disco: i CV e i PDF passano da Supabase
  Storage, il PDF Agent restituisce byte in memoria.
- L'unica directory scrivibile su Vercel è `/tmp`; non viene usata dal backend.
- I log sono JSON su stdout (`configure_logging`) e non contengono testo di CV,
  lettere o token.

## Rate limit condiviso

La migrazione `0021_rate_limit.sql` sposta il limiter da memoria a Postgres:
la funzione `rate_limit_hit(key, limit, window)` aggiorna
`rate_limit_hits` sotto advisory lock, quindi tutte le istanze Vercel
condividono lo stesso contatore. Se il database non risponde la rotta fa
fail-closed con `503 rate_limit_unavailable`. Un processo senza database
configurato (solo test locali) usa la finestra in memoria.
