# ApplyMe

ApplyMe è una web app che aiuta l’utente a trasformare la ricerca di lavoro in un flusso assistito e revisionabile: profilo professionale da CV e link, ricerca di annunci, adattamento del CV per una posizione e lettera di presentazione. L’utente mantiene il controllo sui contenuti e sulle azioni.

## Stato iniziale
Questo repository parte dai prompt di coordinamento. La cartella iniziale contiene `ext_tools.txt` con due repository da valutare (`joeyism/linkedin_scraper` e `omkarcloud/indeed-scraper`); la UI è in `frontend/` (Vite, React, TypeScript) con dati demo. La direzione visiva è documentata più sotto. Le scelte architetturali e la struttura vengono aggiornate man mano che i componenti si integrano.

## Agenti e responsabilità

1. `prompt_STYLING.md` — GPT Luna 6: definisce prima questo README e la struttura del progetto, quindi realizza UI e base frontend.
2. `prompt_PDF_AGENT.md` — Claude Sonnet 5.5: legge questo README e sviluppa il sottosistema in `/PDF_Agent`, dopo aver confrontato approcci PDF sicuri, gratuiti e senza MCP locale.
3. `prompt_BACKEND_A2A2U.md` — DeepSeek V4 Flash: legge questo README e coordina backend Python, Supabase, orchestrazione A2A2U, scraping e integrazione.

Sequenza consigliata: completare prima il README e la struttura/UI iniziale; avviare poi i task PDF e backend dopo che la documentazione è disponibile. Il backend dovrà rileggere periodicamente la cartella per integrare il lavoro effettivo.

## Funzioni previste

- Profilo da CV e link facoltativi a portfolio/LinkedIn.
- Ricerca annunci da fonti selezionate con filtri e parole chiave.
- Salvataggio, confronto e ranking trasparente degli annunci.
- Adattamento del CV con versioni separate, confronto e revisione utente.
- Lettera di presentazione successiva alla revisione del CV.
- Cronologia delle applications e delle attività degli agenti.
- Dati cache/stimati chiaramente indicati come tali, con provenienza e confidenza.

## Stack e architettura di partenza
- Backend: Python.
- Dati e autenticazione: Supabase/Postgres, con Storage e Row Level Security secondo necessità.
- AI iniziale: Groq tramite variabile ambiente; provider sostituibile in seguito con Gemini.
- PDF: servizio/sottosistema isolato nella directory `/PDF_Agent`, invocabile dal backend senza richiedere un MCP locale sulla macchina dell’utente.
- Frontend: React 19 + TypeScript su Vite, con Tailwind CSS 4 e React Router; dati demo e client API isolato in `frontend/`.

Ogni componente deve poter essere sviluppato localmente con dati demo e configurazioni placeholder. Nessuna chiave deve essere versionata. Scraping e uso delle fonti devono rispettare accessibilità, termini e limiti applicabili.

## Struttura prevista
La struttura definitiva va scelta e documentata dal primo agente prima di creare il codice. Come minimo dovrà rendere distinguibili frontend, backend Python, `/PDF_Agent`, schema/migrazioni Supabase e documentazione, senza duplicare modelli o responsabilità. Questo schema è intenzionalmente un punto di partenza, non un vincolo sui nomi delle directory:

```text
ApplyMe/
├── README.md
├── ext_tools.txt
├── prompt_STYLING.md
├── prompt_PDF_AGENT.md
├── prompt_BACKEND_A2A2U.md
├── .env.example
├── frontend/          # UI React e client API
├── backend/           # API e orchestrazione Python (da confermare)
├── PDF_Agent/         # parsing, trasformazione e anteprima PDF
├── supabase/          # migrazioni, policy e seed non personali
└── docs/              # architettura e contratti tra componenti
```

## Configurazione ambiente
Copiare `.env.example` in `.env` e inserire chiavi personali solo localmente. Il `.env` fornito è un placeholder per i primi test Groq; non è una credenziale valida. `.env` deve essere escluso da Git.

```env
GROQ_API_KEY=API_DI_GROQ
```

## Clonare il repository

`PDF_Agent/` è un **submodule** del repository privato
[`Lexy0825/applyme-pdf-agent`](https://github.com/Lexy0825/applyme-pdf-agent)
(v0.1.0), cosi lo stesso servizio si puo usare in altri progetti senza
duplicarlo. Dopo il clone va inizializzato:

```bash
git clone https://github.com/Lexy0825/ApplyMe.git
git -C ApplyMe submodule update --init --recursive
```

Aggiornarlo a una versione nuova: `git -C PDF_Agent fetch --tags && git -C
PDF_Agent checkout v0.1.1`, poi commit del gitlink. Il backend parla con il
servizio via HTTP, quindi nessun import cambia.

## Avvio
### Frontend

```bash
cd frontend
npm install
npm run dev
```

L'interfaccia risponde su http://127.0.0.1:5173. Build di verifica: `npm run build` (typecheck + bundle).

Backend Python, Supabase e PDF Agent documentano i rispettivi comandi nelle loro cartelle; il flusso di autenticazione è collegato e verificato in locale.

## Frontend (UI/UX)

La UI vive in `frontend/` e non contiene logica di scraping o generazione PDF; l'autenticazione passa dal backend Supabase e la sessione resta nel client.

**Direzione visiva.** Il prodotto è trattato come un tavolo di revisione documenti: canvas freddo (`paper` #F4F6F3), testo blu-nero (`ink` #131F2E), fogli bianchi separati da filetti, evidenziatore giallo (`marker` #F2D74E) per le aggiunte e barratura rossa per le rimozioni. *Source Serif 4* per CV, anteprime e titoli; *Instrument Sans* per l'interfaccia. Rail scuro a sinistra con le sezioni, pannello “fascicolo” a destra su dettaglio e revisione.

**Viste.** `/` (landing), `/accedi`, `/iscriviti` (CAPTCHA, consenso cookie e opt-in marketing), `/conferma-email` (attesa conferma e reinvio), `/auth/conferma` (consumo del link Supabase), `/profilo` (link e profilo normalizzato con provenienza per campo), `/cv` (versioni e anteprima), `/ricerca` (filtri e risultati), `/annunci/:jobId` (dettaglio, stipendio dichiarato, affinità dal ranking), `/tailoring/:jobId` (diff con accettazione per modifica e approvazione), `/lettera/:jobId` (sbloccata solo dopo l'approvazione), `/applicazioni` (cronologia e attività), `/impostazioni` (fonti, limiti, privacy).

**Dati.** `frontend/src/lib/api.ts` è l'unico punto di contatto. Profilo, ricerca, dettaglio annuncio, CV, tailoring e lettera leggono il backend compat (`/api/profile`, `/api/jobs/search`, `/api/jobs/{id}`, `/api/cv/versions`, `/api/cv/tailoring/{jobId}/changes`, `/api/letters/{jobId}`, `PUT /v1/profiles/me`) tramite il proxy Vite, con fallback ai mock in `frontend/src/mocks/data.ts` solo quando il backend non risponde; un 401/403 è mostrato come errore di accesso senza dati demo, mentre un 404 produce uno stato vuoto. La pagina dichiara l'origine (backend o demo). Le candidature vengono inviate via email dal backend quando SMTP è configurato. `frontend/src/lib/backend.ts` mappa `JobOut`/`EstimateValue` e il documento CV JSON-Resume del PDF Agent sui modelli di vista.

**Stato integrazione.** Profilo, ricerca, dettaglio, CV, tailoring e lettera sono collegati in lettura al backend compat. Login e registrazione usano Supabase Auth tramite il backend: la registrazione crea un account non confermato, non restituisce una sessione e i consensi vengono applicati solo dopo il consumo del link email. La sessione viene rinnovata dal client e non serve più un `VITE_API_TOKEN` statico. Sono collegati end-to-end (verificato il 2026-11-27, vedi `docs/status/2026-11-27.md`): caricamento e parsing del CV, profilazione, ricerca con affinità, tailoring con accettazione per modifica, approvazione del CV, lettera, esportazione PDF con foto, invio email con i due allegati e richiesta di revisione finale.

## Backend (Task 3)

Il backend vive in `backend/` (FastAPI + orchestrazione A2A2U) e parla con il frontend tramite due superfici: `/api/...` per il client UI esistente e `/v1/...` come API canonica documentata in `docs/api.md` e `docs/openapi.json`.

```bash
cd backend
uv sync
cp ../.env.example ../.env   # inserire le chiavi solo in locale
uv run uvicorn app.main:app --reload --port 8000
```

Comandi di verifica: `uv run python scripts/demo_offline_run.py` (motore completo con LLM fake, nessun DB), `uv run python scripts/export_openapi.py`, `uv run python scripts/check_sources.py "python" 5`.

- **Dati**: migrazioni SQL idempotenti in `supabase/migrations/` con RLS su ogni tabella utente, cache delle stime separata (`job_estimates`) e versioni CV immutabili. Guida: `supabase/README.md`.
- **Flusso**: `docs/a2a2u.md` (stati, guardie, timeout/retry, idempotenza) e `docs/architecture.md`.
- **Fonti**: `docs/scraping.md` — Arbeitnow e Remotive via API pubbliche; Indeed e LinkedIn solo fixture, disabilitati, senza scraping live. I due repo di `ext_tools.txt` non sono stati adottati (licenze/termini).
- **Privacy**: `docs/security-privacy.md` — JWT verificato, `user_id` mai dal body, export e cancellazione dati, log redatti.
- **PDF**: `docs/integration-pdf-agent.md` — il backend chiama il servizio isolato; se non è configurato risponde `503 pdf_agent_not_configured`, senza simulare successi.

Stato dichiarato: i 9 passi del flusso sono stati percorsi end-to-end il 2026-11-27 su backend locale, Supabase di progetto e PDF Agent reale (dettaglio e numeri in `docs/status/2026-11-27.md`). Restano non coperti da test automatici l'isolamento RLS con due account (provato a mano) e il deploy dell'API: il backend non è pubblicato, quindi GitHub Pages mostra solo la modalità demo.

## Sicurezza e dati
CV e link professionali contengono dati personali. Conservare solo ciò che serve, separare gli upload privati, applicare autorizzazioni per utente, evitare dati personali nei log e documentare retention/cancellazione. I risultati generati dagli agenti devono restare revisionabili. I dati recuperati dalla cache, come una stima salariale, devono essere distinti visivamente e nell’API dai valori verificati nella fonte.

## Git
Usare commit piccoli e descrittivi. Non aggiungere `.env`, CV, upload, cache o segreti alla storia. Prima di adottare i repository di scraping elencati in `ext_tools.txt`, valutarne licenza, manutenzione, sicurezza e compatibilità con le regole delle fonti.
