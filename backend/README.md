# ApplyMe — backend

API FastAPI, orchestrazione A2A2U, adattatori fonti, integrazione Supabase/PDF
Agent. Python 3.12 (uv scarica l'interprete gestito, così non servono 3.12 o 3.13
già installati).

## Avvio

```bash
cd backend
uv sync                       # crea .venv con Python 3.12 e le dipendenze
cp ../.env.example ../.env    # poi inserisci le tue chiavi (mai committare .env)
uv run uvicorn app.main:app --reload --port 8000
```

- Documentazione interattiva: <http://127.0.0.1:8000/docs>
- Contratto: `docs/openapi.json` (generato), `GET /openapi.json`
- Salute: `GET /health` — dice quali dipendenze mancano, senza esporre segreti
- Config pubblica: `GET /v1/admin/config`

Senza chiavi Supabase il servizio **parte comunque**: gli endpoint dati
rispondono `503 supabase_not_configured` e `/health` riporta `status: degraded`.
Senza `GROQ_API_KEY` l'LLM ricade sul provider `fake` deterministico, che marca
tutto come demo (`is_mock: true`).

## Comandi utili

| Comando | Cosa fa |
|---|---|
| `uv run python scripts/demo_offline_run.py` | esegue l'intero motore A2A2U con LLM fake, store in memoria e fonti fixture (nessun DB, nessuna rete) |
| `uv run python scripts/export_openapi.py` | rigenera `docs/openapi.json` (valida route e modelli) |
| `uv run python scripts/check_sources.py "python" 5` | interroga gli adattatori abilitati |
| `uv run python scripts/seed_demo.py` | utente demo + annunci fittizi (richiede service role) |
| `uv run python -m app.orchestration.worker` | worker dei run in coda (`RUN_EXECUTION_MODE=worker`) |
| `uv run python -m compileall -q app` | controllo statico di sintassi |
| `uv run --extra dev pytest` | suite locale (`tests_local/`): JWT via JWKS reale su loopback + HS256, idempotenza, macchina a stati, client LLM e PDF Agent, adapter fonti su fixture, paginazione keyset, envelope HTTP. Nessuna credenziale, nessuna rete. |

## Variabili d'ambiente

Tutte opzionali tranne dove indicato; nessuna ha un valore reale nel repository.

```env
APP_ENV=local                 # local | staging | production
LOG_LEVEL=INFO
API_PREFIX=/v1
BACKEND_CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174

SUPABASE_URL=                 # richiesto per i dati e l'auth
SUPABASE_ANON_KEY=            # richiesto per i dati e l'auth
SUPABASE_SERVICE_ROLE_KEY=    # richiesto per orchestrazione e catalogo
SUPABASE_JWT_SECRET=          # solo se i token sono HS256 (altrimenti JWKS)
SUPABASE_JWKS_URL=            # vuoto => derivato da SUPABASE_URL
SUPABASE_STORAGE_BUCKET=cv-uploads
CAPTCHA_SECRET=               # firma il CAPTCHA; vuoto => service role
CAPTCHA_TTL_SECONDS=600
AUTH_CONFIRM_REDIRECT_URL=http://127.0.0.1:5173/auth/conferma
AUTH_PENDING_SECRET=          # firma i consensi pre-conferma
AUTH_PENDING_TTL_SECONDS=604800
AUTH_SIGNUP_ADMIN_FALLBACK=false # solo sviluppo: utente non confermato se il mailer è limitato
AUTH_RATE_LIMIT_PER_MINUTE=30
AUTH_RATE_LIMIT_WINDOW_SECONDS=60
AUTH_LOGIN_RATE_LIMIT_PER_WINDOW=10
AUTH_LOGIN_WINDOW_SECONDS=900
SEARCH_RATE_LIMIT_PER_MINUTE=20
LLM_RATE_LIMIT_PER_MINUTE=10
UPLOAD_RATE_LIMIT_PER_MINUTE=20
SEND_RATE_LIMIT_PER_MINUTE=5

LLM_PROVIDER=auto             # auto | groq | gemini | fake
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-120b
GROQ_BASE_URL=https://api.groq.com/openai/v1
GEMINI_API_KEY=               # provider non ancora implementato
GEMINI_MODEL=gemini-2.0-flash

PDF_AGENT_URL=                # vuoto => pdf_agent_not_configured
PDF_AGENT_TOKEN=
PDF_AGENT_TIMEOUT_SECONDS=60

# Invio candidature: senza SMTP_HOST e MAIL_FROM l'endpoint risponde
# email_not_configured e la UI mostra l'errore senza perdere CV o lettera.
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_SECURITY=starttls         # starttls | ssl | none
SMTP_TIMEOUT_SECONDS=20
MAIL_FROM=
MAIL_FROM_NAME=ApplyMe

SOURCES_ENABLED=arbeitnow,remotive
SOURCE_TIMEOUT_SECONDS=15
SOURCE_MAX_RESULTS=40
SOURCE_RATE_LIMIT_PER_MINUTE=12

STEP_TIMEOUT_SECONDS=120
STEP_MAX_ATTEMPTS=3
WORKER_POLL_SECONDS=5
RUN_EXECUTION_MODE=sync       # sync | worker
IDEMPOTENCY_TTL_HOURS=24
MAX_CV_BYTES=8388608
```

`../.env.example` è la copia pronta da usare: ogni variabile qui sopra compare
una sola volta ed è quella letta da `app/config.py`.

## Struttura

```
app/
  main.py            app factory, CORS, request-id, /health
  config.py          Settings da env (nessun segreto nel codice)
  logging.py         JSON con redazione dei dati personali
  api/               deps, errori, serializzatori, router, compat frontend
  core/              sicurezza (JWT/JWKS), paginazione keyset, idempotenza
  db/                gateway Supabase (utente/RLS + service) e repository
  models/            modelli Pydantic = contratto HTTP
  schemas/           re-export del contratto per i consumatori
  agents/            profiling · job_search · ranking · cv_tailoring · cover_letter
  orchestration/     machine (stati/guardie), runner, store, worker, messages
  llm/               base, groq, gemini (stub), fake, prompts/
  sources/           base, arbeitnow, remotive, indeed/linkedin (fixture), normalize, registry
  integrations/      boundary documentati (storage, email SMTP; il client PDF vive in app/pdf_agent.py)
  pdf_agent.py       client del servizio PDF (modulo del task PDF Agent)
scripts/             demo offline, export OpenAPI, probe fonti, seed, migrazioni
tests/               test del PDF Agent (del task PDF; non toccati qui)
```

## Controlli eseguiti

- `uv sync --python 3.12`, `compileall -q app scripts`, import di `app.main`.
- `scripts/export_openapi.py`: 69 path / 83 operazioni scritte in `docs/openapi.json`;
  le rotte di `docs/api.md` sono confrontate con quelle generate (0 differenze).
- `scripts/demo_offline_run.py`: stati, guardie, breakdown del ranking,
  idempotenza dei passi, dead-letter, audit, decisione umana.
- `GET /v1/runs` con lista e dettaglio reali; `resume` dopo un passo che ha
  esaurito i tentativi riparte con un budget fresco (test di regressione).
- Avvio breve di uvicorn: `GET /health` 200, `GET /openapi.json` 200,
  `GET /v1/jobs` e `GET /api/profile` 401 nell'envelope con `request_id`.
- `uv run --extra dev pytest`: 139 test locali (JWKS su loopback, HS256, 401/422/404/405/500
  nell'envelope, replay e conflitto dell'`Idempotency-Key`, transizioni di stato, timeout dei
  client, normalizzazione delle fixture, filtro keyset, pending consents e rate limiter).
- Controllo statico delle migrazioni: dollar-quote bilanciati, foreign key
  risolte, RLS attiva su ogni tabella creata.
- Chiamate live alle fonti Arbeitnow/Remotive e chiamate reali a Groq per
  l'estrazione del profilo, eseguite in locale contro il backend avviato.

## Non verificato (richiede un progetto reale)

- Isolamento RLS fra due account distinti; lo schema è applicato ma il test
  multi-account non è stato eseguito.
- Storage, upload firmati, download e `parse` via PDF Agent.
- Il delivery email Supabase può essere rate-limited: la conferma è stata
  provata con `generate_link` dall'admin API.

I comandi per provarli sono in `supabase/README.md`, `docs/api.md` e
`docs/integration-pdf-agent.md`.
