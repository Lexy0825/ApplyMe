# Architettura ApplyMe

## Vista d'insieme

```
frontend/ (React + Vite)          PDF_Agent/ (servizio isolato, vedi la sua cartella)
        │                                   ▲
        │ HTTP + Bearer JWT                 │ HTTP /v1/extract, /v1/render
        ▼                                   │
backend/app  ──────────────────────────────┘
  api/            router HTTP, deps, errori
  orchestration/  macchina a stati A2A2U, runner, worker, store
  agents/         profiling · job_search · ranking · cv_tailoring · cover_letter
  llm/            Groq (httpx) · Gemini (stub) · fake deterministico
  sources/        adattatori isolati (Arbeitnow, Remotive, fixture Indeed/LinkedIn)
  db/             client Supabase (utente/RLS + service role) e repository
  models/         modelli Pydantic = contratto HTTP
        │
        ▼
Supabase: Postgres + RLS, Auth (JWT), Storage privato (cv-uploads)
```

## Confini tra componenti

| Componente | Responsabilità | Non fa |
|---|---|---|
| `frontend/` | UI, stati di revisione, presentazione di provenienza/confidenza | scraping, auth, parsing PDF |
| `backend/app` | API, orchestrazione, ranking trasparente, persistenza, integrazione LLM/fonti/PDF | parsing o rendering PDF, invio di candidature |
| `PDF_Agent` | parsing/rendering PDF in un processo separato, senza credenziali Supabase | accesso al DB, decisioni di prodotto |
| Supabase | dati, isolamento per utente (RLS), storage privato | logica applicativa |

Il backend chiama il PDF Agent solo server-to-server; il browser non vede mai
l'URL né il token del servizio.

## Perché due client Supabase

- `for_user(token)`: ogni query passa il JWT dell'utente, quindi **RLS è la
  difesa reale**, non un filtro applicativo.
- `service()`: usato solo per scritture di orchestrazione e catalogo (job,
  snapshot, stime, run/step), sempre con `user_id` derivato dal token verificato.

Nessun endpoint accetta `user_id` dal body: `core/security.py` verifica il JWT
(JWKS con cache, fallback HS256) e `UserContext.sub` è l'unica identità fidata.

## Flusso dati di una ricerca

1. `POST /v1/search` → run `search` con i filtri.
2. `job_search` interroga gli adattatori abilitati, normalizza, calcola
   `dedup_key` e scrive `jobs` + una `job_snapshots` per fetch.
3. `ranking` calcola uno score deterministico (competenze, titolo, località,
   freschezza, stipendio) e salva il breakdown in `matches.breakdown`.
4. Il run si ferma in `awaiting_selection`: nessun passo successivo parte senza
   una scelta dell'utente.

## Stime vs fatti

`jobs.salary_*` contiene **solo** ciò che l'annuncio dichiara.
`job_estimates` è una tabella separata con `provenance`, `confidence`, `method`,
`sample_size`, `collected_at`, `expires_at`, `invalidated_at`. I payload degli
annunci espongono solo `salary`; le stime vivono negli endpoint dedicati con
`EstimateValue.is_estimate` sempre `true`, così la UI non può confonderle con un
valore dichiarato.

## Filtri di ricerca

Il profilo estratto dal CV produce una proposta iniziale di filtri
(`/v1/search/filters`): ruolo/parole chiave, località, modalità di lavoro,
competenze, seniority, contratto, retribuzione minima, data, fonti, azienda ed
esclusioni. La proposta viene salvata in `profiles.preferences.search_filters`
solo alla prima chiamata; la pagina Ricerca la mostra come form modificabile e
`PUT /v1/search/filters` salva le modifiche. La keyword viene riverificata sul
testo normalizzato di ogni annuncio, anche quando la fonte restituisce risultati
poco pertinenti. I filtri che le API pubbliche non esprimono (seniority,
contratto, retribuzione, esclusioni) sono applicati dopo il fetch
dell'adattatore; il contratto usa solo i campi strutturati della fonte, non il
testo libero, e se il dato manca l'annuncio non viene nascosto. Prima del limite
finale i risultati delle fonti vengono alternati, così una fonte non satura la
pagina escludendo l'altra.

## Esecuzione dei run

- `RUN_EXECUTION_MODE=sync` (default): il run viene eseguito nella richiesta, così
  il prodotto funziona senza processi di background.
- `RUN_EXECUTION_MODE=worker`: l'endpoint crea il run e risponde subito;
  `python -m app.orchestration.worker` lo preleva con
  `claim_agent_runs` (`FOR UPDATE SKIP LOCKED` + lease `claimed_at`).

## Stato delle verifiche

Il progetto Supabase è configurato in locale: signup pubblico, conferma email,
login, refresh, consensi e rate limit auth sono stati provati contro il servizio
reale. Restano da provare con due account distinti l'isolamento RLS completo e
lo Storage; i percorsi che richiedono il DB rispondono
`503 supabase_not_configured` finché non vengono impostate le variabili
d'ambiente.
