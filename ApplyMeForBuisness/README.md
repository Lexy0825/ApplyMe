# ApplyMe for Business

Portale di recruiting separato dall’app consumer di ApplyMe. Permette a
un’azienda verificata di caricare una bozza di annuncio, estrarre requisiti
modificabili e ottenere una shortlist di candidati spiegata, senza leggere CV
privati.

Questa parte **non è collegata alla pagina principale** e non viene servita
dall’app consumer. Vive sul branch `feature/applyme-for-business`, nel folder
`ApplyMeForBuisness/`, ed è costruita per poter essere deployata come servizio
autonomo.

---

## 1. Consumer vs business

| | App consumer | ApplyMe for Business |
|---|---|---|
| Utente | Candidato | Azienda / recruiter |
| Ingresso | `frontend/` (Vite, porta 5173) | `ApplyMeForBuisness/frontend/` (Vite, porta 5174) |
| Backend | `app.main:app` (porta 8000) | `app.business.main:app` (porta 8001) |
| Dati personali | Profilo, CV, candidature dell’utente | Proiezione consensuale dei candidati |
| Matching | Annuncio → candidato | Bozza annuncio → candidati |
| Accesso | Account confermato | Account confermato + azienda verificata dall’admin |
| Relazione con l’altra app | Nessun import o link al portale business | Usa auth/SMTP/Supabase condivisi, ma è un processo separato |

Il codice backend business sta in `backend/app/business/` e non viene montato
da `backend/app/main.py`. Il frontend business è una seconda applicazione Vite:
`frontend/src/App.tsx` non è stato modificato e non esiste alcun link dalla UI
consumer.

### Struttura

```text
ApplyMeForBuisness/
├── README.md
├── docs/
│   └── openapi.business.json       # generato dal vero entrypoint FastAPI
├── frontend/                       # app Vite/React separata
│   ├── .env.example
│   ├── package.json
│   ├── src/
│   └── vite.config.ts
├── scripts/
│   ├── benchmark_matching.py
│   └── export_openapi.py
└── supabase/migrations/
    ├── 0001_business_accounts.sql
    ├── 0002_candidate_search.sql
    ├── 0003_business_matching.sql
    └── 0004_business_demo_seed.sql

backend/app/business/
├── main.py          # FastAPI separato, docs su /business/docs
├── routes.py        # router /business/v1
├── models.py        # validazione Pydantic
├── matching.py      # estrazione requisiti + ranking deterministico
├── repository.py    # PostgREST/service role
└── service.py       # onboarding, admin, run, contatti, privacy
```

Il backend è condiviso come repository, non come processo: due entrypoint
distinti permettono deploy, scaling e CORS indipendenti. Auth, error envelope,
gateway Supabase e trasporto SMTP sono riusati per non duplicare sicurezza e
credenziali.

---

## 2. Flusso di registrazione e verifica admin

1. L’azienda crea un account dal portale business. La registrazione usa gli
   endpoint auth esistenti (`/v1/auth/signup`), con conferma email Supabase e
   CAPTCHA.
2. Dopo la conferma, `POST /business/v1/onboarding` crea:
   - `business_accounts` con stato `pending`;
   - `business_members` con ruolo `owner`.
3. Il backend invia una mail a `BUSINESS_ADMIN_EMAIL` con i dati aziendali e il
   link al portale admin. Se SMTP non è configurato, la richiesta **non**
   simula un invio: resta `pending` e viene registrata in
   `business_notifications` come `queued`, con codice esplicito.
4. L’admin accede al portale con un account la cui email è in
   `BUSINESS_ADMIN_EMAILS`, controlla i dati e approva, rifiuta o sospende.
5. Lo stato viene scritto nel database, non nei metadata JWT. Finché
   `business_accounts.status != 'verified'`, gli endpoint di bozze e matching
   rispondono `403 business_not_verified`.
6. Ogni decisione finisce in `business_admin_audit`; l’azienda riceve una mail
   con l’esito, se SMTP è disponibile.

Il ruolo admin è un’allowlist server-side. Un utente non può diventare admin
modificando un payload o un token.

---

## 3. Privacy: chi può essere cercato

Il matching **non legge `profiles`, `profile_facts` o `cv_versions`**. Usa solo
`candidate_search_profiles`, una proiezione derivata con:

- `recruiter_visible = false` come default;
- campi normalizzati (ruoli, skill, lingue, località, modalità, seniority);
- nessuna email, telefono o testo del CV;
- opt-in revocabile tramite `PUT /business/v1/candidate-visibility`.

La tabella ha RLS owner-only per il candidato. Le aziende non hanno una policy
di lettura: il backend usa il service role solo dopo aver verificato
l’azienda, e restituisce referenze pseudonime (`cand-…`), non identità o
contatti. Una richiesta di contatto resta `pending` finché il candidato non
esprime interesse; i contatti non vengono mai rivelati nella lista match.

### Demo senza dati personali

`0004_business_demo_seed.sql` inserisce 12 candidati sintetici con
`is_demo = true`, `user_id = null` e `recruiter_visible = true`. Servono per
provare il flusso end-to-end senza usare profili reali. Il check constraint
impedisce che una riga demo abbia un proprietario.

L’attivazione su utenti reali richiede un passaggio successivo nell’app
consumer: un toggle esplicito “visibile ai recruiter” che chiami
`PUT /business/v1/candidate-visibility` e un worker che aggiorni la proiezione
dai dati verificati. Finché quel toggle non esiste, gli utenti reali restano
invisibili.

---

## 4. Matching a stadi

La pipeline evita di scorrere migliaia di righe per ogni annuncio.

### Stadio 0 — gate

- azienda `verified`;
- run valida e non duplicata;
- solo candidati con `recruiter_visible = true`;
- nessun accesso a CV o profili privati.

### Stadio 1 — pre-filtro indicizzato

La RPC `business_prefilter_candidates` applica, in SQL:

- sovrapposizione `role_families`;
- sovrapposizione delle competenze obbligatorie;
- lingue, località/remote e modalità di lavoro;
- banda seniority e anni minimi.

Indici principali:

- GIN su `role_families`, `skills`, `languages`, `locations`, `work_modes`;
- B-tree su `(seniority_band, years_experience)`;
- B-tree su `last_active_at`;
- GIN su `search_tsv`;
- HNSW su `embedding` con filtro `recruiter_visible AND embedding IS NOT NULL`.

Il risultato è limitato a `BUSINESS_PREFILTER_LIMIT` (default 400). Il database
non restituisce l’intero archivio.

### Stadio 2 — retrieval

La stessa RPC ordina il set ridotto combinando similarità vettoriale (quando
job e candidato hanno un embedding) e ranking lessicale
`ts_rank_cd(... websearch_to_tsquery(...))`, poi attività recente. La query è
sempre `LIMIT`-ata.

Il repository passa un embedding deterministico di token (`hash_embedding`) per
rendere operativo il percorso vettoriale senza un modello esterno. Non è un
embedding semantico: in produzione un worker può scrivere embedding reali nella
colonna `vector(384)`; HNSW è già predisposto.

### Stadio 3 — hard constraints

Sul set ridotto il backend verifica:

- tutte le competenze obbligatorie;
- tutte le lingue obbligatorie;
- anni minimi;
- compatibilità con le modalità richieste.

### Stadio 4 — scoring deterministico

Pesi salvati nel breakdown:

| Componente | Peso |
|---|---:|
| competenze | 35% |
| ruolo | 25% |
| seniority | 15% |
| località / modalità | 10% |
| attività recente | 10% |
| lingue | 5% |

Il punteggio è riproducibile e non usa un LLM. Ogni risultato contiene
`components`, `matched_skills`, `missing_skills` e una spiegazione leggibile.
Il limite finale è `BUSINESS_MAX_RESULTS` (default 100).

### Stadio 5 — persistenza e polling

`business_match_runs` conserva stato, hash dei requisiti, idempotency key,
tempi e `stage_counts` (`eligible`, `prefiltered`, `hard_filtered`, `scored`,
`returned`). I risultati sono uno snapshot in `business_match_candidates`.

`BUSINESS_MATCH_EXECUTION_MODE=background` risponde subito e usa
`BackgroundTasks`; `sync` esegue nel request (utile per test e processi
singoli). Il frontend fa polling di `GET /business/v1/match-runs/{id}`.

---

## 5. API

Prefisso: `/business/v1`. Specifica generata:
`docs/openapi.business.json`.

Principali endpoint:

- `GET /me`
- `POST /onboarding`
- `GET|POST /job-drafts`
- `GET|PATCH /job-drafts/{id}`
- `POST /job-drafts/{id}/analyze`
- `POST /job-drafts/{id}/match-runs` (`Idempotency-Key` obbligatorio)
- `GET /match-runs/{id}`
- `GET /match-runs/{id}/candidates`
- `POST /match-results/{id}/contact-request`
- `PUT /candidate-visibility`
- `GET /admin/companies?status=pending`
- `POST /admin/companies/{id}/approve|reject|suspend`

Health: `GET /health` sullo stesso processo business.

---

## 6. Setup environment

Nel `.env` della root (mai versionato):

```dotenv
# Supabase condiviso
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
SUPABASE_JWT_SECRET=

# Auth consumer: la conferma email deve tornare al portale business
AUTH_CONFIRM_REDIRECT_URL=http://127.0.0.1:5174/conferma

# SMTP condiviso
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_SECURITY=starttls
MAIL_FROM=
MAIL_FROM_NAME=ApplyMe

# Business
BUSINESS_ADMIN_EMAIL=tuo-indirizzo@example.com
BUSINESS_ADMIN_EMAILS=tuo-indirizzo@example.com
BUSINESS_PORTAL_URL=http://127.0.0.1:5174
BUSINESS_CORS_ORIGINS=http://localhost:5174,http://127.0.0.1:5174
BUSINESS_MATCH_EXECUTION_MODE=background
BUSINESS_PREFILTER_LIMIT=400
BUSINESS_MAX_RESULTS=100
BUSINESS_MATCH_RATE_LIMIT_PER_MINUTE=20
```

Note:

- `BUSINESS_ADMIN_EMAIL` riceve le richieste; `BUSINESS_ADMIN_EMAILS` è
  l’allowlist che può usare `/admin`. Se l’allowlist è vuota viene usata la
  prima email admin.
- L’admin deve avere un account confermato; non serve un account aziendale.
- `AUTH_CONFIRM_REDIRECT_URL` deve essere tra i Redirect URL consentiti in
  Supabase. Se resta puntato al frontend consumer, il link di conferma apre
  l’app sbagliata.
- Nessun segreto va nel frontend: `VITE_*` contiene solo URL pubblici.

Frontend business (`ApplyMeForBuisness/frontend/.env`):

```dotenv
VITE_BUSINESS_API_URL=
VITE_AUTH_API_URL=
```

Vuoto significa stesso origin: il proxy Vite inoltra `/business` al backend
business (8001) e `/v1` al backend consumer (8000). In produzione impostare URL
distinti.

---

## 7. Migrazioni

Le migrazioni business sono **additive** e vanno applicate dopo tutte quelle
consumer (`supabase/migrations/0001…0010`), nell’ordine:

1. `0001_business_accounts.sql`
2. `0002_candidate_search.sql`
3. `0003_business_matching.sql`
4. `0004_business_demo_seed.sql`

Abilitano `pgcrypto`, `pg_trgm` e `vector`, creano tabelle, RLS, funzioni
`public.is_business_member`, `public.business_prefilter_candidates`, indici e
seed sintetico.

Applicazione tramite SQL editor Supabase, `psql` oppure lo script dedicato.
Con `DATABASE_URL` nel `.env` della root:

```bash
cd backend
uv sync --extra migrate
uv run python ../ApplyMeForBuisness/scripts/apply_migrations.py
```

Lo script applica solo questi quattro file, uno per transazione, e salta
quelli già registrati in `business_schema_migrations`. In alternativa:

```bash
psql "$DATABASE_URL" -f ApplyMeForBuisness/supabase/migrations/0001_business_accounts.sql
psql "$DATABASE_URL" -f ApplyMeForBuisness/supabase/migrations/0002_candidate_search.sql
psql "$DATABASE_URL" -f ApplyMeForBuisness/supabase/migrations/0003_business_matching.sql
psql "$DATABASE_URL" -f ApplyMeForBuisness/supabase/migrations/0004_business_demo_seed.sql
```

Il seed è idempotente sui 12 id sintetici. Non inserisce utenti Auth.

---

## 8. Avvio locale

Servono tre processi separati.

### 1) Backend consumer (auth)

```bash
cd backend
uv sync --extra dev --python 3.12
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2) Backend business

```bash
cd backend
uv run uvicorn app.business.main:app --host 127.0.0.1 --port 8001 --reload
```

Docs: <http://127.0.0.1:8001/business/docs>
Health: <http://127.0.0.1:8001/health>

### 3) Frontend business

```bash
cd ApplyMeForBuisness/frontend
npm install
npm run dev
```

Portale: <http://127.0.0.1:5174>

Percorso di prova:

1. Registrati con un’email reale e conferma il link.
2. Compila l’onboarding aziendale.
3. L’admin (allowlist) accede e approva da `/admin`.
4. Crea una bozza, analizza i requisiti, avvia il matching.
5. Con il seed demo la shortlist contiene candidati sintetici e score spiegati.

---

## 9. Verifica e strumenti

### Test e lint backend

```bash
cd backend
uv run ruff check .
uv run pytest
```

La suite include `tests_local/test_business_*.py`.

### Build frontend business

```bash
cd ApplyMeForBuisness/frontend
npm run build
```

### OpenAPI

```bash
cd backend
uv run python ../ApplyMeForBuisness/scripts/export_openapi.py
```

Lo script istanzia il vero `app.business.main:app`, quindi la specifica
versionata corrisponde alle route montate. Non modificare il JSON a mano.

### Benchmark

```bash
cd backend
uv run python ../ApplyMeForBuisness/scripts/benchmark_matching.py
uv run python ../ApplyMeForBuisness/scripts/benchmark_matching.py --seed-only
```

Il primo comando usa 10.000 candidati sintetici; `--seed-only` usa i 12 record
del seed demo. Stampa conteggi per stadio (`indexed_prefilter`,
`hard_constraints`, `scored`, `returned`) e tempi per stadio.

Per il piano di esecuzione PostgreSQL reale:

```bash
DATABASE_URL=postgresql://... \
uv run python ../ApplyMeForBuisness/scripts/benchmark_matching.py \
  --explain --database-url "$DATABASE_URL"
```

L’EXPLAIN richiede `psycopg` (`uv sync --extra migrate`) e un database con le
migrazioni applicate. Il benchmark Python non sostituisce EXPLAIN ANALYZE.

---

## 10. Deploy

Il portale è pronto per essere deployato come due servizi separati.

### Backend business

Comando:

```bash
cd backend
uv run uvicorn app.business.main:app --host 0.0.0.0 --port 8001
```

Impostare tutte le env business e condividere le credenziali Supabase/SMTP con
il backend consumer. Configurare CORS con l’origin reale del frontend
business. Il servizio non serve l’app consumer.

### Frontend business

```bash
cd ApplyMeForBuisness/frontend
npm ci
VITE_BUSINESS_API_URL=https://business-api.example.com \
VITE_AUTH_API_URL=https://api.example.com \
npm run build
```

Pubblicare `dist/` su hosting statico. Il rewrite SPA deve servire
`index.html` per `/dashboard`, `/admin`, `/conferma`, ecc.

### Auth

- Supabase deve consentire il redirect di conferma al dominio del portale
  business.
- Il backend business verifica lo stesso JWT del consumer tramite JWKS.
- Non condividere `SUPABASE_SERVICE_ROLE_KEY` con il browser.

### Migrazioni e seed

Applicare le quattro migrazioni business in produzione. Il seed demo è
facoltativo e può essere omesso: in quel caso il matching reale richiede prima
l’attivazione dell’opt-in consumer.

---

## 11. Limiti noti

- **Nessun toggle consumer**: l’endpoint `candidate-visibility` esiste, ma la
  UI per attivarlo nell’app consumer non è parte di questo branch. Gli utenti
  reali restano invisibili finché non viene collegata.
- **Nessuna pubblicazione annuncio**: le bozze business non vengono pubblicate
  nel catalogo consumer né generano candidature.
- **BackgroundTasks locale**: in un deploy multi-istanza serve una coda
  condivisa (es. worker/queue); `BackgroundTasks` non sopravvive al riavvio del
  processo.
- **Embedding**: l’hash embedding è deterministico e lessicale, non semantico.
  La colonna vettoriale e HNSW sono pronte, ma gli embedding dei candidati
  reali richiedono un worker/modello.
- **Contatto**: la richiesta resta `pending`; non esiste ancora l’interfaccia
  candidato per accettare e condividere i contatti.
- **Outbox email**: le notifiche `queued/failed` sono registrate e visibili,
  ma non c’è retry automatico.
- **Verifica admin manuale**: nessuna verifica automatica di dominio/P.IVA.
- **Paginazione risultati**: l’API limita a 100 risultati e non espone ancora
  un cursore keyset pubblico; lo snapshot è per-run.
- **Benchmark SQL**: senza PostgreSQL/psycopg il benchmark misura la pipeline
  Python e i predicati simulati, non il piano reale. L’EXPLAIN è documentato
  ma va eseguito nell’ambiente con database.

---

## 12. Attivazione futura nella main page

Questa parte è deliberatamente **non collegata** adesso. Per attivarla:

1. Aggiungere nell’app consumer un’impostazione privacy “Visibile ai recruiter
   verificati”, spenta di default, che chiami
   `PUT /business/v1/candidate-visibility`.
2. Generare/aggiornare `candidate_search_profiles` solo dopo consenso
   esplicito, da profilo e CV approvati, senza esporre i dati grezzi.
3. Aggiungere una route consumer separata o un link “Sei un’azienda?” solo
   quando il portale è pronto; non importare componenti business in
   `frontend/src/App.tsx`.
4. Configurare il deploy dei due servizi e le migrazioni.
5. Solo allora introdurre un feature flag per il collegamento.

Nessuna di queste modifiche è inclusa nel branch attuale: il portale business è
isolato e testabile separatamente.
