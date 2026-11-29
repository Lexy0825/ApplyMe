# ApplyMe — frontend

Interfaccia web di ApplyMe: profilo professionale, ricerca annunci, revisione del CV adattato, lettera di presentazione e cronologia delle candidature.

## Avvio

```bash
cd frontend
npm install
npm run dev
```

- Dev server: http://127.0.0.1:5173
- Build di verifica: `npm run build` (esegue `tsc --noEmit` e `vite build`)
- Solo typecheck: `npm run typecheck`

Stack: Vite, React 19, TypeScript, React Router 7, Tailwind CSS 4 (`@tailwindcss/vite`), icone `lucide-react`, font self-hosted (`@fontsource-variable/instrument-sans`, `@fontsource-variable/source-serif-4`). Nessuna chiamata a Google Fonts a runtime.

## Direzione visiva

Il prodotto è un tavolo di revisione documenti, non una dashboard generica.

| Token | Valore | Uso |
| --- | --- | --- |
| `paper` | `#F4F6F3` | canvas dell'app |
| `surface` | `#FFFFFF` | fogli CV, pannelli |
| `ink` | `#131F2E` | testo, rail, pulsanti primari |
| `rule` | `#C9D2CE` | filetti e bordi |
| `marker` | `#F2D74E` | evidenziatore: modifiche accettate e stato corrente |
| `verified` | `#1F6B4F` | dato dichiarato dalla fonte |
| `alert` | `#A8402F` | testo rimosso, errori |

- *Source Serif 4* per CV, anteprime e titoli; *Instrument Sans* per interfaccia e dati (cifre tabellari).
- Layout: rail scuro 232px con le sezioni; canvas chiaro con margini ampi; pannello "fascicolo" a destra su dettaglio annuncio e revisione.
- Elemento caratterizzante: il diff del CV, con testo originale barrato, proposta evidenziata in giallo e nota a margine sul perché della modifica.
- Provenienza sempre visibile: chip colorati per fonte, modalità di lavoro, freschezza e stipendio dichiarato. Le stime salariali non sono mostrate.
- Responsive da 360px: il rail diventa barra superiore con sheet di navigazione. Focus da tastiera visibile (giallo sulle superfici scure), `prefers-reduced-motion` rispettato.

## Struttura

```text
frontend/
├── index.html
├── src/
│   ├── main.tsx, App.tsx
│   ├── styles/index.css        # token @theme e stili base
│   ├── components/             # AppShell, DiffRow, CvSheet, Badge, StepFlow…
│   ├── pages/                  # le otto viste
│   ├── mocks/data.ts           # opzioni locali delle impostazioni
│   ├── types/index.ts          # modelli di vista
│   └── lib/
│       ├── api.ts              # integrazione backend
│       ├── backend.ts          # mapping JobOut + EstimateValue
│       ├── appState.tsx        # annunci salvati e CV approvato
│       ├── format.ts           # valuta e date it-IT
│       └── useAsync.ts
└── README.md
```

## Rotte

| Rotta | Vista |
| --- | --- |
| `/` | landing pubblica con accesso e registrazione |
| `/accedi` | login Supabase; se l’email non è confermata mostra il reinvio |
| `/iscriviti` | registrazione con CAPTCHA, consenso cookie e opt-in marketing |
| `/conferma-email` | attesa della conferma e reinvio del link |
| `/auth/conferma` | consumo del link Supabase e creazione della sessione |
| `/profilo` | link professionali, profilo normalizzato con provenienza |
| `/cv` | versioni del CV e anteprima del foglio |
| `/ricerca` | keyword, fonte, località, remoto, risultati e salvataggi |
| `/annunci/:jobId` | dettaglio, requisiti, stipendio dichiarato, fascicolo |
| `/tailoring/:jobId` | diff del CV, accetta/rifiuta per modifica, approvazione |
| `/lettera/:jobId` | editor e anteprima; richiede CV approvato |
| `/applicazioni` | cronologia con stati e attività degli agenti |
| `/impostazioni` | fonti, limiti di ricerca, filtri salvati, privacy |

## Collegamento al backend

Il backend espone una superficie compat per i modelli di vista della UI (`backend/app/api/compat.py`). Il client la usa per:

| Funzione | Endpoint |
| --- | --- |
| Profilo normalizzato | `GET /api/profile` |
| Salvataggio link | `PUT /v1/profiles/me` |
| Ricerca annunci | `GET /api/jobs/search` |
| Dettaglio annuncio | `GET /api/jobs/{id}` |
| Versioni CV | `GET /api/cv/versions` |
| Caricamento e parsing CV | `POST /v1/cv/upload-url` → Storage firmato → `POST /v1/cv/documents` → `POST /v1/cv/documents/{id}/parse` |
| Proposta di adattamento | `GET /api/cv/tailoring/{jobId}/changes` |
| Lettera | `GET /api/letters/{jobId}` |

In sviluppo Vite inoltra `/api` e `/v1` a `http://127.0.0.1:8000` (vedi `vite.config.ts`): le richieste restano same-origin, quindi non serve modificare il CORS del backend. Avviare il backend sulla 8000 e impostare in `.env.local`:

```env
VITE_SUPABASE_URL=<url-progetto>
VITE_SUPABASE_ANON_KEY=<chiave-anon-pubblica>
```

Non serve più un `VITE_API_TOKEN` statico: dopo login il client conserva la sessione Supabase e allega l'access token alle chiamate. La registrazione invece non crea subito una sessione: conserva un pending token firmato in `localStorage`, porta a `/conferma-email` e attiva l'account solo quando `/auth/conferma` consuma il link Supabase. Il refresh token viene usato per rinnovare la sessione; su `401` la sessione viene cancellata e si torna a `/accedi`. URL e chiave anon pubblica Supabase servono per caricare i PDF tramite ticket firmato; la chiave service role resta solo sul backend. Se il backend non risponde o rifiuta l'accesso, la UI mostra l'errore senza sostituire i dati con contenuti di esempio. Un **404** produce uno stato vuoto.

In produzione impostare `VITE_API_BASE_URL` all'origine del backend (e configurare CORS lì): il proxy Vite esiste solo in sviluppo.

`src/lib/backend.ts` converte `JobOut` nel modello di vista (stipendio dichiarato e match del ranking), il documento CV JSON-Resume del PDF Agent in `CvContent` (basics, summary, work, education, skills; `tailored_sections` e `keywords_added` mostrano l'adattamento), le proposte di tailoring in `CvChange` e la lettera nel suo view model.

## Stato dell'integrazione

- **Autenticazione:** signup pubblico Supabase, conferma email, login, refresh e reinvio; gli account non confermati non ricevono sessioni.
- **Profilo, ricerca, dettaglio annuncio, CV, tailoring, lettera e candidature:** in lettura dal backend; gli errori sono mostrati e i 404 diventano stati vuoti.
- **Scritture:** il salvataggio link usa `PUT /v1/profiles/me`; le decisioni di tailoring e approvazione CV restano locali.
- **Candidature:** lette da `/api/applications`.
- **PDF Agent:** il caricamento e il parsing PDF creano una versione CV; l'esportazione PDF non è ancora collegata.
- **Fonti:** la ricerca usa gli adapter configurati nel backend; in caso di errore mostra un messaggio senza sostituire i risultati.
- **Candidature:** l'invio via email parte solo dopo l'approvazione di CV e lettera e richiede SMTP configurato nel backend.

## Test end-to-end (Playwright)

Coprono un percorso vero contro il backend locale: accesso, upload del CV,
ricerca, adattamento del CV, lettera e invio con il dialogo di conferma. In più
controllano con axe le pagine principali e salvano screenshot a 360 px. Non c'è
un workflow CI: sono comandi manuali.

```bash
cd frontend
npm install
npm run e2e:install     # scarica Chromium per Playwright
```

Servono quattro pezzi accesi (in terminali diversi):

```bash
# 1. Supabase locale con le migrazioni applicate
supabase start

# 2. Un utente di test già confermato (la registrazione vera richiede il clic
#    sul link ricevuto per email, che in un test non possiamo ricevere)
cd frontend
SUPABASE_URL=http://127.0.0.1:54321 \
SUPABASE_SERVICE_ROLE_KEY=<service role key locale> \
npm run e2e:user        # crea e2e@applyme.test / applyme-e2e-password

# 3. Sink SMTP che salva le mail in .e2e-mail/ invece di spedirle
cd ..
python backend/scripts/dev_smtp_sink.py --port 1025 --out .e2e-mail

# 4. Backend con provider LLM finto e mail verso il sink
cd backend
APP_ENV=local LLM_PROVIDER=fake \
MAIL_HOST=127.0.0.1 MAIL_PORT=1025 MAIL_FROM=applyme@example.test \
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Poi:

```bash
cd frontend
npm run e2e
```

- `E2E_EMAIL` / `E2E_PASSWORD` cambiano le credenziali usate dal test.
- `E2E_NO_WEB_SERVER=1` evita che Playwright avvii un secondo Vite: utile se il
  dev server è già su `http://127.0.0.1:5173`.
- Report HTML in `frontend/e2e/report`, trace e screenshot dei fallimenti in
  `frontend/e2e/test-results` (entrambi in `.gitignore`).
- Gli screenshot a 360 px di landing, accesso e ricerca finiscono in
  `frontend/e2e/screenshots`.

Le asserzioni aspettano gli stati asincroni con `expect(...).toBeVisible()` e
`page.waitForResponse()`: nessun `waitForTimeout`.
