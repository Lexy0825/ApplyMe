# Deploy su Firebase (Hosting + Cloud Functions)

Il frontend statico va su **Firebase Hosting**, il backend FastAPI su **Cloud
Functions 2nd gen** in Python. Supabase resta auth, database e storage: qui
cambia solo dove girano i due pezzi.

```
browser ──► Firebase Hosting (frontend/dist, rewrite SPA, header)
                │
                └─► https://europe-west1-<project>.cloudfunctions.net/server ──► FastAPI (backend/main.py)
                                          │
                                          └─► Supabase (auth, Postgres, storage)
```

## File aggiunti

| File | Ruolo |
| --- | --- |
| `firebase.json` | hosting (`public: frontend/dist`, rewrite SPA, header di sicurezza) e functions (sorgente `backend/`, runtime `python312`) |
| `.firebaserc` | alias di progetto, **da sostituire** con il tuo project id |
| `backend/main.py` | entrypoint della funzione `server`: rimuove un prefisso `/server`, rende rileggibile il body della richiesta e avvolge l'app ASGI con `a2wsgi.ASGIMiddleware` |
| `backend/requirements.txt` | dipendenze per Cloud Functions, generate da `pyproject.toml` (extra `deploy`) |
| `backend/pyproject.toml` | nuovo extra `deploy` = `firebase-functions`, `a2wsgi` (non servono per l'uso locale) |

L'app in `app/main.py` non cambia: le funzioni HTTPS ricevono esattamente le
stesse route di Uvicorn, quindi `/health`, `/v1/*` e `/api/*` restano identici.

## Setup una volta sola

```bash
firebase login
firebase projects:create applyme-demo     # oppure usa un progetto esistente
```

Poi metti il project id in `.firebaserc` al posto di `applyme-demo`.

Cloud Functions richiede il piano **Blaze** (pay-as-you-go) sul progetto: senza,
il deploy delle funzioni viene rifiutato. Hosting da solo resta nel piano
gratuito.

### Secret (Secret Manager)

Solo le chiavi che espongono dati o spendono credito stanno nei secret:

```bash
firebase functions:secrets:set SUPABASE_SERVICE_ROLE_KEY
firebase functions:secrets:set SUPABASE_JWT_SECRET
firebase functions:secrets:set GROQ_API_KEY
```

### Variabili non segrete

Crea `backend/.env.<project-id>` (è già ignorato da git) con i valori pubblici e
di configurazione, ad esempio:

```
APP_ENV=production
BACKEND_CORS_ORIGINS=https://<project-id>.web.app,https://<project-id>.firebaseapp.com
SUPABASE_URL=https://<ref>.supabase.co
SUPABASE_ANON_KEY=<anon key>
AUTH_CONFIRM_REDIRECT_URL=https://<project-id>.web.app/auth/conferma
BUSINESS_PORTAL_URL=https://<project-id>.web.app
```

`SUPABASE_URL`, `SUPABASE_ANON_KEY`, `APP_ENV` e `BACKEND_CORS_ORIGINS` sono
obbligatorie: senza CORS aggiornato il browser blocca le chiamate del frontend
pubblicato.

## Build e deploy

```bash
# 1. dipendenze delle funzioni, rigenerate quando cambia pyproject.toml
cd backend && uv export --extra deploy --no-dev --no-hashes --format requirements-txt > requirements.txt && cd ..

# 2. frontend puntato all'URL della funzione
cd frontend
VITE_API_BASE_URL="https://europe-west1-<project-id>.cloudfunctions.net/server" npm run build
cd ..

# 3. deploy
firebase deploy --only hosting,functions --project <project-id>
```

## Comportamento del path (accertato, non assunto)

L'URL pubblicato è `https://europe-west1-<project>.cloudfunctions.net/server`, e
il frontend appende i propri path: le chiamate reali sono
`…/server/api/profile`, `…/server/v1/auth/captcha`, `…/server/health`. Per questo
`VITE_API_BASE_URL` è l'URL della funzione **senza** altri segmenti, e la
funzione non si chiama `api` (eviterebbe `/api/api/...`).

Cosa arriva davvero al container, verificato sul codice che spediamo:

- La documentazione Firebase (Call functions via HTTP requests, 2nd gen) dice:
  *“With Express and Flask app routing, the function name is added as a prefix
  to the URL paths in the app you define”* — il nome della funzione fa parte del
  path pubblico.
  Fonte: <https://firebase.google.com/docs/functions/http-events?gen=2nd>
- `functions_framework` 3.10.2, il server che Google esegue per Python
  (`backend/.venv/Lib/site-packages/functions_framework/__init__.py`,
  `_configure_app`), monta l'handler su `"/"` e `"/<path:path>"` e inoltra
  `PATH_INFO` così com'è: **non** rimuove il nome della funzione.
- `firebase_functions` 0.6.0 (`https_fn.on_request`) non riscrive il path:
  passa la request all'handler senza modifiche.

Poiché il framework ha un catch-all, un `/server/health` non filtrato arrivava
letteralmente a FastAPI e produceva `404` (provato: senza rimozione del prefisso
`/server/health` → `404 not_found`, con rimozione → `200`). Perciò
`backend/main.py` toglie un eventuale `/server` iniziale
(`_strip_function_prefix`) e lascia intatto il resto: lo stesso container
risponde sia a `…/server/health` (URL cloudfunctions.net) sia a `…/health` (URL
diretto `.a.run.app`). La regressione è coperta da
`backend/tests_local/test_firebase_entrypoint.py`.

### Build obbligatoria per il deploy

La build che va pubblicata su Hosting deve conoscere l'URL della funzione:

```bash
cd frontend
VITE_API_BASE_URL="https://europe-west1-<project>.cloudfunctions.net/server" npm run build
```

Senza quella variabile la build è pensata per lo sviluppo same-origin
(`connect-src 'self'`) e in produzione ogni chiamata API verrebbe bloccata
dalla CSP prima della rete.

### CSP: come nasce e cosa contiene

`frontend/vite.config.ts` calcola `apiOrigin = new URL(VITE_API_BASE_URL).origin`
(quindi **senza** il path `/server`) e lo aggiunge a `connect-src`. L'origin
finisce in due posti, entrambi generati dal plugin:

- il `<meta http-equiv="Content-Security-Policy">` in `index.html`;
- la CSP in `dist/_headers`, per il deploy su Firebase Hosting.

Esempio verificato con `VITE_API_BASE_URL=https://europe-west1-demo.cloudfunctions.net/server`:

```
connect-src 'self' https://*.supabase.co https://europe-west1-demo.cloudfunctions.net
```

In `vite dev` la CSP non viene iniettata (resta invariata), e `frame-ancestors`
nel meta viene ignorato dal browser come da specifica: vale l'header, che Hosting
applica solo in produzione (`firebase.json`). HSTS è emesso solo fuori da `dev`.

### Body delle richieste POST

`functions_framework` legge il body della richiesta in un hook `after_request`
(`read_request` → `flask.request.get_data()`) **dopo** che la vista ha risposto.
Poiché `a2wsgi.ASGIMiddleware` ha già consumato lo stream WSGI, la seconda
lettura riceve zero byte prima di `CONTENT_LENGTH` e werkzeug solleva
`ClientDisconnected`: la risposta diventa un 500 senza body (o un reset visto
dal browser). Per questo `backend/main.py::_buffer_request_body` legge il body
una volta e lascia a entrambi i lettori un `wsgi.input` rileggibile.

Lo stesso vale per le richieste **chunked** (`Transfer-Encoding: chunked`), che
non hanno `CONTENT_LENGTH`: entrambi i lettori ricavano la dimensione da
quell'header, quindi il body arrivava a FastAPI vuoto e ogni endpoint
rispondeva 422. Ora il body viene letto fino a fine stream (cap 16 MiB),
`CONTENT_LENGTH` viene impostato a quanto letto davvero e i lettori successivi
trovano un `BytesIO` con gli stessi byte.

Verificato con il runner reale: `POST /server/v1/auth/login` → 200 con token,
`POST` con JSON malformato → 422, `POST` da 2 MB → 404 JSON, `POST` chunked →
stessa risposta del `POST` con `Content-Length`.

## Verifica dopo il deploy

```bash
curl https://<project-id>.web.app/                      # 200, index.html
curl https://<project-id>.web.app/applicazioni          # 200, stessa app (rewrite SPA)
curl https://europe-west1-<project-id>.cloudfunctions.net/server/health
```

`/health` deve riportare `status: ok` e le dipendenze `supabase`, `llm`,
`pdf_agent`. Se è `degraded`, manca una variabile d'ambiente.

## Limiti noti

- **Header HTTP**: `firebase.json` dichiara `nosniff`, `X-Frame-Options`,
  `Referrer-Policy`, `Permissions-Policy`, COOP/CORP e HSTS per tutte le
  risposte, più cache lunga sugli asset con hash. L'emulatore Hosting locale
  serve correttamente le rewrite ma **non applica il blocco `headers`**:
  verificato in locale, va ricontrollato con `curl -I` dopo il primo deploy
  reale. La CSP resta nel `<meta>` del build.
- **Limiter e denylist in-process**: con più istanze Cloud Functions il rate
  limit e la revoca dei token non sono condivisi (vedi `SECURITY.md`). Per un
  deploy a utenti reali servono Redis/Upstash.
- **Cold start**: la prima richiesta dopo un periodo di inattività paga
  l'avvio di Python e delle dipendenze; `min_instances` alza il costo.
- **PDF Agent**: `PDF_AGENT_URL` deve puntare a un servizio raggiungibile da
  internet; senza, parsing PDF e PDF delle candidature non funzionano.
- **Email**: senza SMTP configurato l'invio candidatura resta non operativo.
- **Dimensione**: le dipendenze Python (Supabase, ecc.) stanno nei limiti delle
  funzioni, ma se crescono conviene passare a Cloud Run con un container.
