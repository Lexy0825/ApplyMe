# ApplyMe

ApplyMe è una web app che accompagna una candidatura dalla lettura del CV
all'invio dell'email, mantenendo ogni passaggio sotto il controllo dell'utente.
Non è un bot che si candida al posto tuo: è un tavolo di lavoro che prepara il
materiale, spiega perché un annuncio è più adatto di un altro e ti lascia
decidere cosa approvare, cosa correggere e cosa inviare.

In pratica: carichi un CV PDF, ApplyMe estrae un profilo strutturato, cerca
annunci su fonti pubbliche, li ordina con un punteggio di affinità trasparente,
adatta il CV a una posizione specifica, prepara la lettera di presentazione,
genera i due PDF e — solo dopo la tua approvazione esplicita — invia la
candidatura dal servizio SMTP della piattaforma, con il tuo nome come
mittente visibile e il tuo indirizzo confermato in Reply-To. Ogni candidatura
resta tracciata.

> **Stato**: prodotto funzionante in locale, verificato end-to-end il
> 27 novembre 2026. Il deploy è configurato come **un progetto Vercel con tre
> servizi** (`web`, `portal`, `api`) nel `vercel.json` della radice; i due
> backend non sono più processi separati, il router business è montato in
> `app.main:app`. Dettagli e limiti in [Stato e limiti](#stato-e-limiti).

---

## Cosa fa, in concreto

Il percorso principale è quello di Marco, un utente inventato usato anche per
la verifica end-to-end:

1. **Crea l'account.** Registrazione con CAPTCHA e consensi, conferma via email
   Supabase, login e refresh della sessione. Finché l'email non è confermata
   l'account non riceve una sessione.
2. **Carica il CV.** Il browser carica il PDF direttamente su Supabase Storage
   con un ticket firmato; il backend registra il documento, rifiuta i duplicati
   tramite SHA-256 e chiede al PDF Agent di estrarre testo, sezioni, competenze
   e — se presente — la foto profilo.
3. **Ottiene un profilo.** Il backend estrae headline, summary, esperienze,
   istruzione, lingue e competenze. Ogni fatto conserva fonte, confidenza e
   provenienza. Location, seniority e anni di esperienza vengono ricavati dal
   CV anche quando il modello li omette. Dal profilo viene proposta una ricerca
   iniziale, modificabile.
4. **Cerca annunci.** La pagina Ricerca interroga le fonti abilitate, applica i
   filtri, normalizza e deduplica i risultati e mostra perché un annuncio è
   stato scartato quando la ricerca torna vuota.
5. **Confronta l'affinità.** Ogni annuncio riceve un punteggio 0–100 calcolato
   da un agente deterministico, con il dettaglio di competenze, titolo,
   località, freschezza e seniority. Nessun LLM decide il punteggio.
6. **Adatta il CV.** Per l'annuncio scelto, un agente propone modifiche
   sezione per sezione. Vedi originale barrato, testo proposto, motivo e
   keywords aggiunte; accetti o rifiuti ogni modifica. L'originale non viene
   mai sovrascritto: l'approvazione crea una nuova versione.
7. **Scrive la lettera.** La lettera si può generare solo da un CV approvato.
   È una bozza modificabile, con anteprima; solo dopo la tua approvazione può
   essere allegata a un invio.
8. **Genera i PDF.** CV e lettera vengono renderizzati dal PDF Agent separato.
   Il CV può usare il template `modern` (colore accento e foto) o `classic`
   (monocromatico); la lettera usa il layout classico.
9. **Invia e traccia.** Scegli il destinatario (ApplyMe prova anche a leggere
   l'email o il link di candidatura dalla pagina originale), invii dal servizio
   SMTP della piattaforma con CV e lettera in allegato (Reply-To: il tuo
   indirizzo confermato), e la candidatura compare in **Applicazioni** con
   stato e cronologia eventi.
10. **Chiede una revisione finale** (facoltativa). La richiesta viene registrata
    e, se SMTP è configurato, notificata al revisore. Se SMTP manca, ApplyMe lo
    dice esplicitamente: non simula un invio riuscito.

### Cosa non fa

- **Non si candida da solo.** Nessun passo automatico contatta un'azienda o
  invia un'email. L'invio è sempre un'azione esplicita dell'utente.
- **Non inventa esperienze.** L'adattamento riordina e riformula ciò che è già
  nel CV; le modifiche restano visibili e accettabili una per una. Il modello
  può comunque sbagliare, per questo nulla viene applicato senza revisione.
- **Non usa scraping aggressivo.** LinkedIn e Indeed esistono solo come fixture
  locali e non generano traffico. Non ci sono login automatici, CAPTCHA bypass
  o rotazione di proxy.
- **Non confonde stime e dati dichiarati.** Lo stipendio mostrato su un annuncio
  è solo quello scritto dalla fonte; le stime vivono in una tabella separata e
  non entrano nel punteggio di affinità.
- **Non finge un invio senza SMTP.** L'endpoint risponde
  `email_not_configured` e la UI mostra l'errore, senza perdere CV o lettera.
- **Non è un servizio di recruiting.** Il portale B2B in
  `ApplyMeForBuisness/` è un prototipo separato, non collegato alla UI
  consumer.

---

## Architettura

```text
Browser (React 19 + Vite)
   │  HTTP + Bearer JWT
   │  /api/...   superficie compat per la UI
   │  /v1/...    API canonica
   ▼
Backend FastAPI (Python 3.12)
   ├── api/            router, dipendenze, errori, serializzatori
   ├── orchestration/  macchina a stati, runner, worker, store
   ├── agents/         profiling, job_search, ranking, tailoring, letter
   ├── sources/        adattatori isolati per le fonti annunci
   ├── llm/            Groq, fake deterministico, stub Gemini
   ├── db/             client Supabase (utente/RLS + service role)
   └── integrations/   storage, email SMTP, contatto annuncio
   │
   ├──► Supabase: Postgres + RLS, Auth, Storage privato
   ├──► PDF Agent (servizio HTTP separato, submodule)
   ├──► Fonti annunci (API pubbliche o con chiave)
   ├──► LLM (Groq; senza chiave usa il provider fake)
   └──► SMTP della piattaforma, Reply-To dell'utente (solo su invio esplicito)
```

| Componente | Responsabilità | Non fa |
|---|---|---|
| `frontend/` | UI, revisione, anteprime, presentazione di provenienza e confidenza | parsing PDF, ranking, invio email |
| `backend/app` | API, orchestrazione, ranking, persistenza, integrazione LLM/fonti/PDF | rendering PDF, invio automatico di candidature |
| `PDF_Agent/` | parsing e rendering PDF in un processo isolato | accesso al database, decisioni di prodotto, LLM |
| Supabase | dati, isolamento per utente con RLS, Auth, Storage privato | logica applicativa |
| SMTP | consegna dell'email di candidatura o della richiesta di revisione | generazione di contenuti |

Il browser non vede mai l'URL né il token del PDF Agent: il backend lo chiama
solo server-to-server.

### Due superfici API

- `/v1/...` è l'API canonica, documentata in `docs/api.md` e generata in
  `docs/openapi.json`.
- `/api/...` è una superficie di compatibilità che restituisce i modelli di
  vista già usati dal frontend (`camelCase`), senza duplicare la logica di
  business.

In sviluppo Vite inoltra `/api` e `/v1` a `http://127.0.0.1:8000`, quindi le
richieste restano same-origin e non serve configurare CORS. In produzione si
imposta `VITE_API_BASE_URL` all'origine del backend.

---

## Il flusso interno: A2A2U

Il backend non è una sequenza di funzioni sparse: ogni operazione importante è
una **run** con una macchina a stati esplicita.

```text
created → profiling → searching → ranking → awaiting_selection
                                                   │
                         (job scelto)              │ (nessuna scelta)
                                                   ▼
                                              tailoring
                                                   │
                                                   ▼
                                           awaiting_review
                                              │        │
                                      (approva)       (rifiuta)
                                              ▼        ▼
                                           letter   completed
                                              │
                                              ▼
                                       awaiting_approval
                                              │
                                              ▼
                                          completed
```

I punti di approvazione sono reali:

- il **tailoring** richiede una richiesta esplicita e un `job_id`;
- la **lettera** richiede una versione CV in stato `approved` (vincolo ripetuto
  anche nel database);
- l'**invio** richiede CV approvato, lettera approvata e un destinatario.

Ogni passo salva stato, tentativi, durata, output, messaggi e un audit. I piani
sono dati (`PLANS` in `backend/app/orchestration/machine.py`), non `if`
sparsi: aggiungere un passo significa aggiungere una voce e un agente.

Il runner gestisce timeout per passo (`STEP_TIMEOUT_SECONDS`), retry solo per
errori transitori (`STEP_MAX_ATTEMPTS`), idempotenza dei passi e delle
richieste (`Idempotency-Key`), ripresa esplicita dopo un fallimento e, se
`RUN_EXECUTION_MODE=worker`, esecuzione in un processo separato con
`FOR UPDATE SKIP LOCKED`.

---

## Gli agenti, nel dettaglio

### Profiling

Legge il documento CV strutturato prodotto dal PDF Agent e fa due passaggi:

1. **estrazione** di headline, summary, competenze, esperienze, istruzione,
   lingue, location, seniority e anni;
2. **catalogo** ordinato di competenze tecniche, soft skill ed esperienze.

Se il secondo passaggio fallisce, il primo resta valido e la run continua con
un warning. Le competenze strutturate del CV vengono sempre aggiunte ai fatti:
in questo modo il punteggio non cambia da una run all'altra solo perché il
modello ha dimenticato una keyword. Ogni fatto ha `source`, `confidence`,
`is_verified` e `provenance`; i fatti inferiti dal modello non sono presentati
come verificati.

### Ricerca annunci

Interroga gli adattatori abilitati, normalizza i campi, calcola una chiave di
deduplicazione e salva annuncio e snapshot. I filtri che le API pubbliche non
esprimono (seniority, tipo di contratto, stipendio minimo, esclusioni) vengono
applicati dopo il fetch. La keyword viene verificata anche nel testo
normalizzato, perché alcune fonti restituiscono risultati poco pertinenti.

Se una ricerca è vuota, il backend restituisce `filterImpact` con quanti
annunci sono arrivati, quanti sono stati scartati e da quale filtro, oltre a
una possibile keyword più larga da provare. I risultati delle fonti vengono
alternati prima del limite finale, così una fonte non satura la pagina.

### Ranking

Il punteggio è **deterministico e verificabile**: nessun LLM, stessi input →
stesso risultato. I pesi sono salvati in ogni breakdown insieme alla versione
`v2`, così un cambio futuro non riscrive silenziosamente i punteggi storici.

| Componente | Peso | Cosa misura |
|---|---:|---|
| Competenze | 35% | quante competenze del profilo compaiono nell'annuncio |
| Titolo | 25% | parole del profilo o ruoli target nel titolo |
| Seniority | 20% | fascia del profilo contro quella richiesta dal titolo |
| Località | 10% | sede preferita, remoto o sede dichiarata |
| Freschezza | 10% | pubblicato entro 7 / 30 / oltre 30 giorni |

Lo stipendio **non** incide sull'affinità: le stime non sono dati verificati.
Il breakdown restituisce anche una spiegazione leggibile, usata dalla UI per
mostrare i motivi del punteggio.

### Stime salariali

Un passo separato calcola stime per gli annunci che non dichiarano una
retribuzione. Non è un LLM e non fa rete: usa gli annunci già presenti nel
catalogo e salva il risultato in `job_estimates`, con metodo, confidenza,
campione, data di raccolta e scadenza. Le stime non vengono mai presentate come
stipendio dichiarato né usate nel punteggio di affinità; gli endpoint dedicati
le espongono separatamente.

### Adattamento del CV

L'agente produce solo una **proposta**: sezioni con testo originale, testo
adattato, motivo e keywords aggiunte. Il CV di partenza non viene modificato.
L'accettazione può essere parziale (una modifica alla volta) e crea una nuova
versione in stato `pending_review`; l'approvazione la porta ad `approved` e
sblocca la lettera. La versione originale resta sempre recuperabile.

### Lettera di presentazione

Si genera da un CV approvato e dai requisiti dell'annuncio, con tono
configurabile. È una bozza modificabile e deve essere approvata prima
dell'invio. Il backend rifiuta la generazione se il CV non è approvato e il
database ha un trigger che ripete il vincolo.

---

## Dati, provenienza e sicurezza

Supabase è il backend dati:

- **Postgres** con migrazioni SQL idempotenti in `supabase/migrations/` e RLS
  su ogni tabella utente;
- **Auth** per registrazione, conferma email, login, refresh e revoca;
- **Storage** privato `cv-uploads`, con percorso `{user_id}/{document_id}/file`
  e policy per prefisso utente.

Tabelle principali:

| Area | Tabelle |
|---|---|
| Profilo | `profiles`, `profile_facts` |
| CV | `cv_documents`, `cv_versions`, `cv_tailorings` |
| Annunci | `jobs`, `job_snapshots`, `sources`, `user_sources`, `searches` |
| Ranking | `matches`, `saved_jobs` |
| Stime | `job_estimates` (separata dai valori dichiarati) |
| Orchestrazione | `agent_runs`, `agent_steps`, `agent_messages`, `idempotency_keys` |
| Candidature | `cover_letters`, `applications`, `application_events` |
| Audit | `audit_log` |

Alcune scelte importanti:

- **L'identità viene dal JWT**, mai dal body: `user_id` è sempre `sub` del token
  verificato (JWKS con cache, fallback HS256).
- **RLS è la difesa reale** per i dati utente; il client con service role viene
  usato solo per scritture di orchestrazione e catalogo condiviso.
- **Upload diretto e firmato**: il browser carica su Storage, il backend non
  proxa i byte. Vengono controllati firma `%PDF-`, MIME, dimensione, SHA-256 e
  duplicati.
- **Versioni CV immutabili**: un trigger blocca la modifica del contenuto di una
  versione approvata o superata; ogni tailoring crea una nuova bozza.
- **Log redatti**: i campi personali (`cv_text`, `content`, `email`, token,
  ecc.) non finiscono nei log applicativi.
- **Rate limit** per auth, ricerca, upload, LLM e invio.
- **Email**: indirizzi normalizzati e protetti da header injection; gli allegati
  sono solo i PDF finali.
- **Diritti dell'utente**: `GET /v1/privacy/export` esporta i dati e
  `POST /v1/privacy/purge` cancella i dati applicativi e gli oggetti Storage
  dell'utente.

Nessuna chiave reale è versionata. `.env` è escluso da Git; il repository
contiene solo `.env.example` con placeholder.

---

## PDF Agent

`PDF_Agent/` è un **submodule** del repository privato
[`Lexy0825/applyme-pdf-agent`](https://github.com/Lexy0825/applyme-pdf-agent),
pinnato a `v0.2.1`. È un servizio autonomo, con il proprio `pyproject.toml`,
README, test e licenza MIT: può essere usato in altri progetti senza portarsi
dietro ApplyMe.

Non ha sessione utente, non ha chiavi Supabase e non chiama LLM. Riceve bytes e
restituisce dati o un PDF nuovo:

- **sanitize**: rifiuta file non PDF, vuoti, cifrati, troppo grandi o con troppe
  pagine; rimuove azioni e contenuti attivi;
- **extract**: legge il text layer, taglia il CV in sezioni IT/EN e produce uno
  schema JSON-Resume con provenienza per campo;
- **OCR opzionale**: se una pagina non ha testo, la rasterizza e la legge con
  RapidOCR; senza extra OCR lo dichiara invece di restituire un CV muto;
- **photo**: rileva il volto nella prima pagina e aggiunge un ritaglio JPEG in
  `basics.photo`, senza upload esterni;
- **render**: HTML+CSS → PDF con xhtml2pdf, riaprendo il risultato per
  verificarlo. `classic` è monocromatico, `modern` aggiunge colore accento e
  foto; `compact` è un alias di `classic` per i chiamanti storici.

Il servizio è raggiungibile solo dal backend e risponde con errori stabili
(`unauthorized`, `validation_error`, `payload_too_large`,
`renderer_unavailable`, `render_failed`). Se non è configurato, il backend
risponde `503 pdf_agent_not_configured` invece di simulare un PDF.

---

## Fonti annunci

| Fonte | Accesso | Stato tipico |
|---|---|---|
| **Jobicy** | API pubblica, senza chiave | attiva (remoto, `geo=italy`) |
| **Remotive** | API pubblica, senza chiave | attiva (keyword riverificata localmente) |
| **inPA** | REST pubblica WordPress | attiva (concorsi della PA) |
| **Adzuna** | API con chiave gratuita | implementata; `disabled` senza `ADZUNA_APP_ID`/`ADZUNA_APP_KEY` |
| **Jooble** | API con chiave regionale | implementata; `disabled` senza `JOOBLE_API_KEY` |
| **Careerjet** | API partner | implementata; `disabled` senza `CAREERJET_AFFID` |
| **Arbeitnow** | API pubblica | disponibile ma fuori dal default (portale tedesco) |
| **Indeed / LinkedIn** | fixture locali | `fixture_only`, disabilitate, nessun traffico di rete |

Le fonti senza chiave sono il default operativo. Le tre fonti con chiave
restano nel catalogo ma rispondono `disabled` finché le variabili non vengono
impostate; la ricerca continua con le altre e la UI le mostra come non attive.
Nessun adattatore aggira termini, CAPTCHA o rate limit.

---

## API principali

La documentazione interattiva è su `http://127.0.0.1:8000/docs`; il contratto
generato è in `docs/openapi.json`.

| Funzione | Endpoint |
|---|---|
| Registrazione / login / conferma | `/v1/auth/*` |
| Profilo e fatti | `GET /api/profile`, `GET/PUT /v1/profiles/me`, `GET /v1/profiles/me/facts` |
| Upload CV | `POST /v1/cv/upload-url` → Storage → `POST /v1/cv/documents` |
| Parsing CV | `POST /v1/cv/documents/{id}/parse` |
| Profilazione da CV | `POST /v1/cv/versions/{id}/profile` |
| Filtri di ricerca | `GET/PUT /v1/search/filters`, `POST /v1/search/filters/regenerate` |
| Ricerca | `POST /v1/search`, `GET /api/jobs/search` |
| Dettaglio annuncio | `GET /api/jobs/{id}`, `GET /api/jobs/{id}/contact` |
| Tailoring | `GET /api/cv/tailoring/{jobId}/changes`, `POST /api/cv/tailoring/{jobId}`, `POST /api/cv/tailoring/{jobId}/accept` |
| Approvazione CV | `POST /v1/cv/versions/{id}/approve` |
| PDF CV | `POST /v1/cv/versions/{id}/render` (template: `modern` default, `classic`, `compact`) |
| Lettera | `POST /v1/letters`, `PATCH /v1/letters/{id}`, `POST /v1/letters/{id}/approve` |
| PDF lettera | `POST /v1/letters/{id}/render` |
| Invio candidatura | `POST /v1/applications/send` |
| Revisione finale | `POST /v1/applications/{id}/request-review` |
| Cronologia | `GET /api/applications`, `GET /v1/applications` |
| Export / cancellazione dati | `GET /v1/privacy/export`, `POST /v1/privacy/purge` |

---

## Struttura del repository

```text
ApplyMe/
├── frontend/                 UI React 19 + TypeScript + Vite
│   └── src/
│       ├── pages/            landing, auth, profilo, CV, ricerca, annuncio,
│       │                     tailoring, lettera, applicazioni, impostazioni
│       ├── components/       shell, diff, sheet CV, badge, step flow…
│       └── lib/              api client, mapping backend, sessione, stato
├── backend/
│   ├── app/
│   │   ├── api/              router /v1 e compat /api
│   │   ├── agents/           profiling, ricerca, ranking, tailoring, lettera
│   │   ├── orchestration/    stati, runner, store, worker
│   │   ├── sources/          adattatori e fixture
│   │   ├── llm/              Groq, fake, stub Gemini
│   │   ├── db/               gateway Supabase e repository
│   │   └── integrations/     storage, email, contatto
│   ├── scripts/              demo offline, migrazioni, OpenAPI, seed
│   └── tests_local/          suite locale senza credenziali o rete
├── PDF_Agent/                submodule: servizio PDF autonomo (MIT)
├── supabase/                 migrazioni SQL, seed e policy
├── docs/                     architettura, API, scraping, stato, evidenze
├── ApplyMeForBuisness/       prototipo B2B separato, non collegato alla UI
└── .env.example              template delle variabili, nessun segreto
```

`frontend/`, `backend/` e `PDF_Agent/` hanno README propri con i dettagli dei
rispettivi comandi.

---

## Avvio in locale

### Prerequisiti

- Python 3.12 e [uv](https://docs.astral.sh/uv/) per backend e PDF Agent;
- Node.js 20.19+ oppure 22.12+ e npm per il frontend (requisito di Vite 8);
- un progetto Supabase (URL, chiave anon, service role);
- opzionale: una chiave Groq per il modello reale (senza, il backend usa il
  provider fake deterministico);
- opzionale: un server SMTP per provare l'invio reale.

### 1. Clone con il submodule

```bash
git clone --recurse-submodules https://github.com/Lexy0825/ApplyMe.git
cd ApplyMe
```

Se il repository è già clonato:

```bash
git submodule update --init --recursive
```

Per aggiornare il PDF Agent a una versione nuova:

```bash
git -C PDF_Agent fetch --tags
git -C PDF_Agent checkout <tag>   # es. v0.2.1
git add PDF_Agent
git commit -m "chore(pdf): update the PDF Agent submodule"
```

Il backend parla con il servizio via HTTP: cambiare versione non richiede
modifiche agli import.

### 2. Configurazione

```bash
cp .env.example .env
```

Il template contiene `GROQ_API_KEY=API_DI_GROQ`: **sostituiscilo con una chiave
reale oppure lascialo vuoto**. Con un valore non valido il provider `auto`
prova Groq e le chiamate falliscono, invece di usare il provider fake.

Compila almeno:

```env
SUPABASE_URL=https://<ref>.supabase.co
SUPABASE_ANON_KEY=<chiave anon pubblica>
SUPABASE_SERVICE_ROLE_KEY=<chiave service role, solo backend>
PDF_AGENT_URL=http://127.0.0.1:8765
PDF_AGENT_TOKEN=dev-token
# opzionale, per il modello reale:
GROQ_API_KEY=
# opzionale, per l'invio email:
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_SECURITY=starttls
MAIL_FROM=
```

`SUPABASE_SERVICE_ROLE_KEY` non deve mai finire nel frontend. Se
`PDF_AGENT_TOKEN` è vuoto il servizio PDF disattiva l'autenticazione: va bene
solo su loopback in sviluppo; in produzione impostare lo stesso token su
backend e PDF Agent.

Il frontend ha bisogno solo delle variabili pubbliche. Crea il file locale
`frontend/.env.local` (non versionato, non presente nel repository):

```env
VITE_SUPABASE_URL=https://<ref>.supabase.co
VITE_SUPABASE_ANON_KEY=<chiave anon pubblica>
# VITE_API_BASE_URL=  # vuoto in sviluppo: usa il proxy Vite
```

### 3. Database

Applica le migrazioni in `supabase/migrations/` con lo script Python (tutto
dentro il repository):

```bash
cd backend
uv sync --extra dev --extra migrate
DATABASE_URL="postgresql://postgres:<password>@db.<ref>.supabase.co:5432/postgres" \
  uv run python scripts/apply_migrations.py
```

Lo script applica i file in ordine e tiene traccia di quelli già eseguiti in
`public.schema_migrations`. Dettagli e query di verifica in
`supabase/README.md`.

In alternativa puoi usare la Supabase CLI, ma non è inclusa nel repository:
serve installarla e inizializzare/linkare il progetto. Senza
`supabase/config.toml` (assente nel repo) i comandi `db push` non hanno il
contesto del progetto:

```bash
npx supabase init          # crea supabase/config.toml (configurazione locale)
npx supabase login
npx supabase link --project-ref <ref>
npx supabase db push
```

### 4. PDF Agent

```bash
cd PDF_Agent
uv venv --python 3.12
uv pip install -e ".[dev]"
# per l'OCR opzionale:
# uv pip install -e ".[dev,ocr]"

PDF_AGENT_TOKEN=dev-token uv run uvicorn app.main:app \
  --host 127.0.0.1 --port 8765
```

Verifica: `curl http://127.0.0.1:8765/health` restituisce `status`, `version` e
`ocr` (vero solo con l'extra OCR installato). Il renderer effettivo compare nei
log del rendering riuscito (`render_ok`, campo `engine`), non in `/health`.

### 5. Backend

```bash
cd backend
uv sync --extra dev
uv run uvicorn app.main:app --reload --port 8000
```

- API: <http://127.0.0.1:8000>
- Documentazione: <http://127.0.0.1:8000/docs>
- Salute: <http://127.0.0.1:8000/health> — elenca le dipendenze mancanti senza
  esporre segreti.

Senza Supabase il servizio parte comunque in modalità degradata e gli endpoint
dati rispondono `503 supabase_not_configured`. Senza Groq il provider fake
marca i contenuti come demo (`is_mock: true`).

### 6. Frontend

```bash
cd frontend
npm install
npm run dev
```

Apri <http://127.0.0.1:5173>. Il proxy Vite inoltra `/api` e `/v1` al backend
sulla 8000.

### Prova senza database

```bash
cd backend
uv run python scripts/demo_offline_run.py
```

Esegue il motore reale con LLM fake, store in memoria e fonti fixture: utile per
vedere stati, guardie, breakdown del ranking, retry, dead-letter e ripresa senza
Supabase e senza rete.

---

## Verifiche

```bash
# backend: suite locale, nessuna credenziale e nessuna rete
cd backend
uv run --extra dev pytest
uv run ruff check .

# PDF Agent
cd ../PDF_Agent
uv run --extra dev pytest -q
uv run --extra dev ruff check app tests scripts

# frontend
cd ../frontend
npm run typecheck
npm run test
npm run build
```

Al 27 novembre 2026 la suite backend contava 222 test verdi, il PDF Agent 47,
e `npm run typecheck` usciva con codice 0. I numeri possono cambiare con nuove
modifiche: i comandi sopra sono la fonte aggiornata.

I comandi che avviano un servizio (`uvicorn`, `npm run dev`) e i `curl` di
health richiedono il processo attivo: non sono test autonomi. I comandi di
test, lint, typecheck e build qui sopra girano senza servizi, tranne il database
richiesto dallo script di migrazione.

---

## Stato e limiti

### Cosa è stato verificato

Il 27 novembre 2026 il percorso è stato eseguito **nell'interfaccia vera**, con
Chromium/Playwright e upload dal file input, su backend locale, Supabase di
progetto, PDF Agent reale e un sink SMTP locale:

- profilo con headline, esperienze, competenze, location, seniority e anni;
- ricerca con annunci reali e un miglior match a **82/100** (Senior Data
  Engineer @ Nebius);
- tailoring con modifiche accettate una per una e CV approvato;
- PDF di 2 pagine con foto, lettera di 1 pagina e due allegati `%PDF-` nel sink;
- candidatura tracciata e revisione finale richiesta, con seconda richiesta
  idempotente.

Screenshot, PDF e `report.json` sono in
[`docs/evidence/2026-11-27-e2e/`](docs/evidence/2026-11-27-e2e/README.md).
Il consuntivo tecnico è in
[`docs/status/2026-11-27.md`](docs/status/2026-11-27.md).

### Limiti dichiarati

- **Backend non pubblicato**: non c'è un deploy API raggiungibile. La build
  statica (`npm run build:pages`) è una demo con dati di esempio e banner
  esplicito, non un'istanza collegata al backend.
- **GitHub Pages non attivo**: il piano GitHub rifiuta Pages per questo
  repository privato (`422`). Serve un piano che lo consenta.
- **Workflow/CI non versionati**: il token disponibile non ha lo scope
  `workflow`; i check restano manuali.
- **Fonti con chiave**: Adzuna, Jooble e Careerjet restano `disabled` finché non
  vengono impostate le rispettive chiavi. Jobicy, Remotive e inPA funzionano
  senza chiave.
- **Isolamento RLS con due account**: provato manualmente, non coperto da un
  test automatico multi-account.
- **Nessun test di carico**: i tempi misurati sono a richiesta singola.
- **OCR**: verificato su scansioni pulite a 300 dpi; foto storte, lingue miste e
  layout complessi non sono stati provati.
- **SMTP**: senza configurazione l'invio e la notifica di revisione non
  partono; la richiesta di revisione viene comunque registrata nell'app.
- **Portale B2B**: `ApplyMeForBuisness/` è separato e non collegato alla UI
  consumer; ha README e limiti propri.

---

## Portale B2B, demo e conformità

Il portale aziende vive sullo stesso deploy, sotto `/portal`, e parla con la
stessa API del consumer (`/business/v1`). Non legge CV privati: usa solo la
proiezione consensuale `candidate_search_profiles`.

| Superficie | Path | Cosa contiene |
| --- | --- | --- |
| Consumer | `/` | profilo, ricerca, tailoring, lettera, candidature |
| Portale | `/portal` | posizioni, match run, shortlist, richieste di contatto, coda admin |
| API | `/api/*`, `/v1/*`, `/business/*` | surface HTTP, `/docs` con `DEMO_MODE` |
| Conformità | `/portal/compliance`, `/portal/derisk` | fascicolo AI Act e strategia di de-risk |

### Account demo

| Account | Password | Cosa mostra |
| --- | --- | --- |
| `admin.example@mail.com` | `Password@1234` | Tutte le pagine: consumer e portale, azienda già verificata |

È un utente Supabase reale creato dalla Admin API (non un token finto, che non
passerebbe la verifica JWT né vedrebbe i dati protetti da RLS).

```bash
cd backend && APP_ENV=local uv run python scripts/seed_demo_account.py
cd ../ApplyMeForBuisness && APP_ENV=local uv run python scripts/seed_demo_candidates.py --count 500
```

Il secondo script popola 500 profili sintetici (`is_demo = true`,
`user_id = null`), idempotenti, senza chiamate a modelli: è quello che rende la
ricerca candidati una demo vera invece di una lista di dodici righe.

> **Attenzione.** Una password pubblicata su un sito raggiungibile permette a
> chiunque di consumare i crediti LLM del proprietario. L'account demo va usato
> solo su un progetto Supabase di demo, con `DEMO_MODE` e quote ridotte; in
> produzione richiede `DEMO_CONFIRM_PRODUCTION=true` (il boot si rifiuta di
> partire altrimenti) e va ruotato prima di aprire il sito.

### Prezzi e limiti

I piani B2B (`/portal/prezzi`) dichiarano tetti, non "illimitato": posizioni,
utenți, run e contatti al mese. I tetti vivono nel database
(`business_entitlements`) e sono applicati dal servizio: superato il limite la
richiesta risponde `402 plan_limit_reached`, non parte una fattura a sorpresa.
Il consumo delle run passa da `business_consume_run`, che è atomico, così due
richieste concorrenti non possono occupare lo stesso ultimo slot.

Sui CV, lato consumer: 8 MB per file, 5 documenti conservati, 25 MB totali per
utente, 5 profilazioni al mese, blocco dei duplicati via SHA-256, archiviazione
dopo 12 mesi di inattività. Lato B2B non si caricano CV.

### Conformità AI Act

Il matching aziendale rientra nell'**Allegato III punto 4(a)**. Il fascicolo
tecnico è in [`docs/ai-act-scoring.md`](docs/ai-act-scoring.md): classificazione,
ruoli provider/deployer, formula di scoring, obblighi con lo stato reale,
registro dei rischi e ciò che manca prima del 2 dicembre 2027. Le pagine
`/portal/compliance` e `/portal/derisk` sono la versione per il cliente.

## Documentazione

- [`docs/architecture.md`](docs/architecture.md) — confini tra componenti e
  flusso dati.
- [`docs/a2a2u.md`](docs/a2a2u.md) — macchina a stati, timeout, retry,
  idempotenza.
- [`docs/api.md`](docs/api.md) e [`docs/openapi.json`](docs/openapi.json) —
  contratto HTTP.
- [`docs/data-model.md`](docs/data-model.md) — tabelle, relazioni e stime.
- [`docs/scraping.md`](docs/scraping.md) — fonti, licenze e regole di condotta.
- [`docs/integration-pdf-agent.md`](docs/integration-pdf-agent.md) — contratto
  con il servizio PDF.
- [`docs/security-privacy.md`](docs/security-privacy.md) — JWT, RLS, retention,
  export e cancellazione.
- [`docs/deploy-vercel.md`](docs/deploy-vercel.md) — tre servizi, rewrite,
  variabili e cosa rompe il deploy.
- [`docs/ai-act-scoring.md`](docs/ai-act-scoring.md) — classificazione alto
  rischio, scoring deterministico, obblighi e stato del fascicolo.
- [`docs/status/2026-11-27.md`](docs/status/2026-11-27.md) — consuntivo della
  verifica end-to-end.
- [`PDF_Agent/README.md`](PDF_Agent/README.md) — contratto e comandi del
  servizio PDF.
- [`frontend/README.md`](frontend/README.md) — viste, design e integrazione.
- [`backend/README.md`](backend/README.md) — API, configurazione e test.
