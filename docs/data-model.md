# Modello dati

Convenzioni: `uuid` PK (`gen_random_uuid()`), `timestamptz` per il tempo, `text`
senza limiti arbitrari, `numeric` per denaro, `jsonb` per payload strutturati,
`lower(label)` per i vincoli case-insensitive.

## Tabelle

| Tabella | Scopo | Ownership |
|---|---|---|
| `profiles` | profilo professionale, preferenze, consensi | utente (RLS) |
| `profile_facts` | competenze/esperienze con provenienza e confidenza | utente |
| `sources` | catalogo fonti (live o fixture) | riferimento (lettura) |
| `user_sources` | toggle per utente | utente |
| `searches` | ricerche salvate | utente |
| `jobs` | catalogo annunci deduplicato | riferimento (scrittura service role) |
| `job_snapshots` | contenuto grezzo immutabile per fetch | riferimento |
| `job_estimates` | **cache** di valori stimati | riferimento |
| `matches` | score + breakdown trasparente | utente |
| `saved_jobs` | annunci salvati | utente |
| `cv_documents` | file CV caricati (path Storage) | utente |
| `cv_versions` | versioni append-only del CV | utente |
| `cv_tailorings` | proposta di adattamento per un annuncio | utente |
| `cover_letters` | lettere di presentazione | utente |
| `applications` | candidature tracciate | utente |
| `application_events` | storico stati | utente |
| `agent_runs` | run di orchestrazione | utente (scrittura service role) |
| `agent_steps` | passi, tentativi, output | utente |
| `agent_messages` | log A2A | utente |
| `idempotency_keys` | replay sicuro delle POST | service role |
| `audit_log` | azioni essenziali senza payload personali | utente (lettura) |

## Vincoli che contano

| Vincolo | Perché |
|---|---|
| `jobs.dedup_key` unique | lo stesso annuncio da due fonti è una sola riga |
| `job_estimates.cache_key` unique | una stima per job, aggiornata invece che duplicata |
| `agent_steps (run_id, step_key)` unique | idempotenza dei passi |
| `agent_runs (user_id, idempotency_key)` unique parziale | una run per chiave |
| `matches (user_id, job_id)` unique | un solo score corrente |
| `applications (user_id, job_id)` unique | una candidatura per annuncio |
| `cv_versions (document_id, version_no)` unique | numerazione coerente |
| `cv_tailorings_accepted_has_version` | "accepted" implica una versione prodotta |
| `cover_letters` trigger | contenuto solo con CV `approved` |
| `cv_versions` trigger | contenuto immutabile dopo l'approvazione |
| `job_estimates_expiry` | nessuna stima senza scadenza |

## Indici

Ogni foreign key è indicizzata (join e `on delete cascade`). In aggiunta:

- `jobs (source_id, last_seen_at desc)`, `jobs (posted_at desc nulls last)`,
  `jobs (lower(company))`, indice parziale `jobs (is_active) where is_active`.
- `job_estimates (attribute, expires_at)`, `(lower(company), lower(role_title))`,
  parziale `(expires_at) where invalidated_at is null`.
- `matches (user_id, score desc)`, `saved_jobs (user_id, saved_at desc)`.
- `cv_versions (user_id, status)`, `cover_letters (user_id, job_id, created_at desc)`.
- `applications (user_id, status, created_at desc)`,
  `application_events (application_id, occurred_at)`.
- `agent_steps (run_id, created_at)`, parziale `(status) where status='failed'`.
- `agent_runs (user_id, created_at desc)`, `(user_id, state)` e parziale sui run attivi.

Le colonne usate nelle policy RLS (`user_id`) sono indicizzate su ogni tabella
utente.

## Stime: cosa c'è dentro una riga di cache

```json
{
  "cache_key": "salary|job:08d0e83f-b8a6-4426-897d-17cd9cecd236|v1",
  "attribute": "salary",
  "value_min": 20875, "value_max": 78987.5, "value_point": 30000,
  "currency": "USD", "period": "year",
  "provenance": "peer_listings",
  "confidence": 0.33,
  "method": "peer_median_market:v1",
  "sample_size": 6,
  "collected_at": "2026-11-14T15:57:13Z",
  "expires_at": "2026-12-14T15:57:13Z",
  "invalidated_at": null
}
```

L'API la espone dagli endpoint dedicati `/v1/estimates` e
`/v1/jobs/{id}/estimate` con `is_estimate: true`, `is_expired` e
`is_invalidated` calcolati. I payload degli annunci contengono solo `salary`.
Nessun percorso converte una stima in `jobs.salary_*`: un annuncio che dichiara
un importo non riceve mai una stima.

### Chi produce le righe

`app/orchestration/estimates.py` (logica pura) + `app/agents/estimates.py`
(step `salary_estimates`). Lo step gira subito dopo `job_search` nei piani
`search` e `full`: prende i `job_ids` appena salvati e scrive in
`job_estimates` tramite `EstimateRepository.upsert_many`. Non usa LLM, non usa
fonti esterne nuove, non fa I/O di rete.

### Metodo

Il campione sono gli annunci **già in `jobs`** che dichiarano sia `salary_min`
sia `salary_max`/`salary_min`, **con valuta e periodo noti**. Il confronto è a
scaglioni, dal più stretto al più ampio:

| Tier | `method` | Richiede | Peso |
|---|---|---|---|
| 1 | `peer_median_role_city` | titolo simile e stessa città normalizzata | 1.0 |
| 2 | `peer_median_role` | titolo simile | 0.85 |
| 3 | `peer_median_company` | stessa azienda | 0.8 |
| 4 | `peer_median_market` | tutto il catalogo (degrado esplicito) | 0.6 |

"Titolo simile" = almeno metà dei token significativi del titolo più corto in
comune, dopo aver scartato rumore (`senior`, `remote`, `minijob`, `m/f/d`…).

Valori: `value_point` = mediana dei punti medi dei peer; `value_min`/`value_max`
= interquartile (p25–p75) dei peer quando ce ne sono ≥ 4, altrimenti coincidono
con il punto (con 1–3 peer un range verrebbe letto come una banda di mercato che
non esiste). `sample_size` è sempre la dimensione reale del campione.

Confidenza: `min(0.75, base(n) × peso_tier)`, con `base` 0.20 / 0.30 / 0.40 per
1 / 2 / 3 peer e `0.40 + 0.05 × (n-3)` oltre, tetto 0.70.

### Limiti dichiarati

- **Nessuna conversione valutaria**: valuta e periodo restano quelli del gruppo
dominante dei peer (`USD/year`, `USD/hour`, …). La stima non viene mai
presentata come EUR.
- Un peer senza valuta o periodo noti non è confrontabile: non entra nel
campione (la sua cifra resta comunque in `jobs.salary_*` come fatto).
- Il campione è una finestra limitata del catalogo (`JobRepository.salary_sample`,
1000 righe attive più recenti), non un censimento.
- Se nessun tier trova peer confrontabili **non viene scritta alcuna riga**:
lo step riporta l'annuncio in `warnings` con `skipped`.

### Cache e idempotenza

`cache_key = salary|job:<uuid>|v1` è deterministico: rieseguire la ricerca
aggiorna la stessa riga (`upsert` su `cache_key`), non ne crea una seconda.
`expires_at = collected_at + 30 giorni` (vincolo DB `job_estimates_expiry`).
Una riga scaduta resta leggibile con `is_expired: true`; una invalidata
(`invalidated_at`) sparisce dalle letture di default e riappare con
`include_invalidated=true`.

Quando un annuncio che aveva una stima passa a dichiarare uno stipendio, lo
step invalida la riga esistente con `invalidated_reason =
listing_declared_salary`, così non convivono un fatto e una stima contraddittoria.

### Problemi noti del campione

Il parser degli stipendi (`app/sources/normalize.py`) non riconosce i periodi
in uscita dal comune (`per task`, `al giorno`): testi come `$1000 per task`
finiscono come `year`. Restano nel campione con il loro valore, quindi una
stima a bassa confidenza può mostrare un intervallo molto ampio: è il motivo per
cui `confidence` e `sample_size` sono esposti e vanno mostrati accanto al numero.

## JSON strutturati principali

- `profiles.preferences`: `{target_roles, locations, remote_only, salary_target, salary_currency, seniority}`.
- `matches.breakdown`: `{version, weights, components:[{key, weight, score, detail}], notes}`.
- `cv_versions.content`: struttura normalizzata prodotta dal PDF Agent (o editata
  dall'utente); il tailoring aggiunge `tailored_sections`, `keywords_added`,
  `source_version_id` in una **nuova** versione.
- `cv_tailorings.proposal`: `{sections:[{heading, items:[{text, source, reason}]}], keywords_added, warnings}`.
