# API HTTP

Base: `http://127.0.0.1:8000` · prefisso versionato `/v1` · OpenAPI in
`docs/openapi.json` (`/docs` per la UI interattiva).

Autenticazione: `Authorization: Bearer <Supabase access token>`. Ogni chiamata
che tocca dati utente richiede un token valido; `user_id` non è mai un parametro.

Errori (envelope uniforme):

```json
{ "error": { "code": "approval_required", "message": "…", "details": {}, "request_id": "…" } }
```

## Endpoint `/v1`

### Autenticazione
Tutti gli endpoint di questo gruppo hanno un rate limit per IP e rispondono
`429 rate_limited` (con `Retry-After`) oltre la soglia.

| Metodo | Percorso | Note |
|---|---|---|
| GET | `/auth/captcha` | challenge aritmetico firmato, TTL `CAPTCHA_TTL_SECONDS` |
| POST | `/auth/signup` | `cookie_consent` obbligatorio, `marketing_consent` opzionale, CAPTCHA obbligatorio; crea un utente Supabase **non confermato** e risponde 201 con `pending_confirmation` + `pending_token`, senza sessione; `email_sent: false` segnala il fallback locale quando il mailer è limitato |
| POST | `/auth/confirm` | consuma `token_hash` oppure `access_token`+`refresh_token`; dopo la verifica applica i consensi e restituisce la sessione. Token scaduto/riusato → `400 confirmation_invalid` |
| POST | `/auth/resend` | `{email, pending_token?}`; richiede a Supabase un nuovo link di conferma |
| POST | `/auth/login` | email e password; sessione solo se l'email è confermata. Altrimenti `403 email_not_confirmed` |
| POST | `/auth/refresh` | rinnova la sessione dal refresh token; rifiuta utenti non confermati |

### Profilo
| Metodo | Percorso | Note |
|---|---|---|
| GET | `/profiles/me` | 404 se il profilo non esiste |
| PUT | `/profiles/me` | upsert su `user_id` |
| GET | `/profiles/me/facts` | filtro `?kind=skill` |
| POST | `/profiles/me/facts` | fatto manuale |
| DELETE | `/profiles/me/facts/{id}` | |
| POST | `/profiles/me/extract` | avvia run `profile` (CV testuale + link) |

### Fonti
| Metodo | Percorso | Note |
|---|---|---|
| GET | `/sources` | catalogo + toggle utente + stato (`live`/`fixture_only`/`disabled`) |
| PUT | `/sources/{id}` | `{"enabled": true}` |
| GET | `/sources/status` | adattatori configurati |

### Ricerca e annunci
| Metodo | Percorso | Note |
|---|---|---|
| POST | `/search` | esegue run `search` e restituisce `SearchResultSet` con `filter_impact`; filtri supportati: `keywords`, `location`, `remote`, `salary_min`, `salary_currency`, `seniority`, `job_types`, `posted_within_days`, `sources`, `company`, `exclude_companies`, `exclude_keywords`, `skills`, `work_modes`, `limit` |
| GET | `/search/filters` | proposta modificabile ricavata dal profilo CV; alla prima chiamata viene salvata in `profiles.preferences.search_filters` |
| POST | `/search/filters/regenerate` | rigenera la proposta dal profilo corrente |
| PUT | `/search/filters` | salva i filtri modificati dall'utente in `profiles.preferences` |
| POST | `/searches` | salva una ricerca |
| GET | `/searches` | |
| DELETE | `/searches/{id}` | |
| GET | `/jobs` | filtri `keywords`, `location`, `remote`, `source_id`, keyset `cursor` (su `posted_at`); un annuncio senza data di pubblicazione chiude la pagina, senza emettere un cursore che salterebbe righe |
| GET | `/jobs/saved` | |
| GET | `/jobs/{id}` | ritorna solo `salary`, il valore dichiarato dalla fonte; nessun campo `salary_estimate` |
| GET | `/jobs/{id}/snapshots` | storico immutabile dei fetch |
| GET | `/jobs/{id}/estimate` | stime con provenienza e scadenza |
| POST/DELETE | `/jobs/{id}/save` | |

#### Impatti dei filtri (`filter_impact`)

`POST /search` restituisce sempre `filter_impact`, così una ricerca vuota può
spiegare il perché invece di mostrare solo «0 annunci»:

| Campo | Tipo | Significato |
|---|---|---|
| `considered` | int | annunci restituiti dalle fonti prima dei filtri post-fetch |
| `dropped` | int | annunci scartati dai filtri |
| `by_filter` | object | id criterio → annunci esclusi: `keywords`, `work_modes`, `remote`, `company`, `exclude_companies`, `exclude_keywords`, `skills`, `seniority`, `job_types`, `salary`, `posted` |
| `keyword_suggestion` | object \| null | `{"keyword": "designer", "matches": 12}`: una parola più ampia da riprovare, con quanti annunci già scaricati la contengono (nel titolo se possibile). Presente solo quando è `keywords` a scartare tutto; privilegia il nome del ruolo, cioè l'ultima parola della query |

Un filtro non scarta mai un annuncio per un valore che la fonte non dichiara
(stipendio, contratto, data): `by_filter` conta solo gli scarti reali, quindi la
somma può essere inferiore a `dropped` quando un annuncio viola più criteri.

`GET /api/jobs/search` espone lo stesso dato in camelCase come `filterImpact`
(`byFilter`, `keywordSuggestion`), ed è quello che usa l'interfaccia per
proporre «Allarga i filtri e cerca» e «Riprova con «designer»».

### Ranking
| Metodo | Percorso | Note |
|---|---|---|
| POST | `/matches/recompute` | run `ranking`, ritorna lo score con `breakdown` |
| GET | `/matches` | ordinati per score |
| GET | `/matches/{job_id}` | |

### CV
| Metodo | Percorso | Note |
|---|---|---|
| POST | `/cv/upload-url` | ticket firmato (bucket privato, limite 8 MiB, solo PDF) |
| POST | `/cv/documents` | registra i metadati dopo l'upload |
| GET | `/cv/documents` | |
| DELETE | `/cv/documents/{id}` | soft delete + rimozione file |
| POST | `/cv/documents/{id}/parse` | PDF Agent → nuova versione `draft`; accetta `Idempotency-Key` |
| GET | `/cv/documents/{id}/versions` | |
| GET | `/cv/versions` | tutte le versioni |
| POST | `/cv/documents/{id}/versions` | versione manuale; accetta `Idempotency-Key` |
| GET | `/cv/versions/{id}` | |
| GET | `/cv/versions/{id}/photo` | foto opzionale estratta dal PDF; `null` se assente |
| POST | `/cv/versions/{id}/profile` | estrae il profilo dalla versione (run `profile`) |
| POST | `/cv/versions/{id}/approve` | sblocca la lettera |

### Tailoring
| Metodo | Percorso | Note |
|---|---|---|
| POST | `/tailorings` | richiede `job_id`, `base_version_id`, `user_requested=true` |
| GET | `/tailorings` | filtro `?job_id=` |
| GET | `/tailorings/{id}` | |
| POST | `/tailorings/{id}/accept` | crea una **nuova** versione `pending_review` |
| POST | `/tailorings/{id}/reject` | la versione base resta intatta |

### Lettere
| Metodo | Percorso | Note |
|---|---|---|
| POST | `/letters` | richiede una versione CV `approved` |
| GET | `/letters` | filtro `?job_id=` |
| GET/PATCH | `/letters/{id}` | modifica del testo |
| POST | `/letters/{id}/approve` | |
| POST | `/letters/{id}/render` | PDF via PDF Agent (502 se non configurato) |

### Candidature
| Metodo | Percorso | Note |
|---|---|---|
| POST | `/applications/send` | invia via SMTP il CV approvato + lettera approvata in PDF |
| POST | `/applications` | una per annuncio; tracciamento manuale senza invio |
| GET | `/applications` | filtro `?status_filter=` |
| GET | `/applications/{id}` | include gli eventi |
| PATCH | `/applications/{id}` | cambio stato + evento |
| DELETE | `/applications/{id}` | |

### Run
| Metodo | Percorso | Note |
|---|---|---|
| POST | `/runs` | `{kind, intent}`, opzionale `Idempotency-Key` |
| GET | `/runs` | timeline, keyset `cursor` |
| GET | `/runs/{id}` | run + step + messaggi agente |
| POST | `/runs/{id}/cancel` | solo da stato non terminale |
| POST | `/runs/{id}/resume` | riprende dopo un errore transitorio |
| POST | `/runs/{id}/decision` | `{"approve": bool}` per gli stati di attesa |

### Stime, admin, privacy, sistema
| Metodo | Percorso | Note |
|---|---|---|
| GET | `/estimates` | `?job_id=` o `?cache_key=`; `cache_key` è la chiave esatta (`salary\|job:<uuid>\|v1`), `include_invalidated=true` per rivedere una stima ritirata |
| POST | `/estimates/{id}/invalidate` | richiede un token service role autenticato |
| GET | `/admin/config` | solo booleani, nessun segreto |
| GET | `/admin/dependencies` | stato dipendenze esterne |
| GET | `/privacy/export` | export completo dei dati utente |
| POST | `/privacy/purge` | `{"confirm": true}` |
| GET | `/health` | fuori dal prefisso `/v1`; 200 anche in `degraded` |

## Superficie `/api` (compatibilità frontend)

`frontend/src/lib/api.ts` chiama oggi questi percorsi; sono adattatori sui
medesimi servizi, con i modelli di vista della UI (nessun prefisso `/v1`):

| Metodo | Percorso | Nota |
|---|---|---|
| GET | `/api/profile` | vista profilo |
| GET | `/api/jobs/search` | ricerca annunci |
| GET | `/api/jobs/{id}` | dettaglio annuncio |
| GET | `/api/cv/versions` | versioni CV |
| POST | `/api/cv/tailoring/{jobId}` | avvia il tailoring per un annuncio |
| POST | `/api/cv/tailoring/{jobId}/accept` | accetta la proposta |
| GET | `/api/cv/tailoring/{jobId}/changes` | modifiche proposte |
| GET | `/api/applications` | candidature |
| GET | `/api/letters/{jobId}` | lettera per annuncio |

## Header utili

| Header | Uso |
|---|---|
| `Authorization: Bearer …` | obbligatorio sui dati utente |
| `Idempotency-Key` | sulle POST canoniche `/v1` che creano run/versioni/lettere; la superficie `/api` usa le guardie di stato delle risorse |
| `X-Request-Id` | correlazione; restituito nella risposta e negli errori |

## Codici di errore stabili

`unauthorized`, `forbidden`, `not_found`, `conflict`, `validation_error`,
`method_not_allowed` (anche 404/405 del framework usano questo envelope),
`supabase_not_configured`, `service_role_not_configured`,
`provider_not_configured`, `provider_not_implemented`, `provider_error`,
`pdf_agent_not_configured`, `pdf_agent_unavailable`, `pdf_agent_rejected`,
`source_disabled`, `source_unavailable`, `source_failed`,
`idempotency_key_reused`, `idempotency_in_progress`, `transition_not_allowed`,
`approval_required`, `upstream_error`.

## Service role key (blocco utente)

Il flusso HTTP di ricerca (`POST /v1/search`, `GET /api/jobs/search`) e tutta
l'orchestrazione A2A2U scrivono su Supabase tramite il client service-role:
le tabelle `agent_runs`, `agent_steps`, `agent_messages` e `idempotency_keys`
hanno RLS con sola SELECT per utenti autenticati; le scritture richiedono
`service_role`. Senza `SUPABASE_SERVICE_ROLE_KEY` il backend parte regolarmente
(`/health` → `supabase:true, auth:true`) ma ogni `POST /search` risponde
`409/503 service_role_not_configured`.

**Azione richiesta all'utente** (non automatizzabile via MCP per policy di
sicurezza):

1. Aprire il dashboard Supabase del progetto ApplyMe (`miuofjurejsgkfztzldq`).
2. Settings → API → copiare il valore `service_role` (secret).
3. Incollarlo in `.env` come `SUPABASE_SERVICE_ROLE_KEY=<valore>`.
4. Riavviare il backend (`uv run uvicorn app.main:app`).
5. Verificare con `POST /v1/search` (con JWT valido) che restituisca annunci
   fixture/live e che `/health` mostri `supabase_service_role: true`.

Il flusso di orchestrazione è già verificato offline tramite
`scripts/demo_offline_run.py` (19/19, usa `InMemoryRunStore` + `NullAgentData`
con fonti LinkedIn/Indeed fixture), che dimostra l'intero percorso
`profiling → searching → salary_estimates → ranking → awaiting_selection`
senza chiavi.

## Stime salariali fuori dai payload degli annunci

`POST /v1/search` continua a eseguire lo step `salary_estimates` prima del
ranking, ma i payload di `/v1/search`, `/v1/jobs` e `/v1/jobs/{id}` non
espongono più `salary_estimate`: contengono solo `salary`, il valore dichiarato
dalla fonte. Le stime restano consultabili dagli endpoint dedicati
`GET /v1/estimates` e `GET /v1/jobs/{id}/estimate`, con provenienza, confidenza e
scadenza. Metodo, scaglioni di confronto e limiti sono descritti in
[data-model.md](data-model.md#metodo).

## Crediti AI e limiti d'uso

`GET /v1/usage` (alias `GET /api/usage`) restituisce il piano reale
dell'utente, il pool mensile di crediti AI e i contatori anti-abuso:

```json
{"plan": "free",
 "period": {"month": "2026-11", "resets_at": "2026-12-01T00:00:00Z"},
 "credits": {"used": 1, "limit": 3, "resets_at": "2026-12-01T00:00:00Z"},
 "items": [
   {"kind": "tailoring", "used": 1, "limit": 0, "daily_used": 1, "daily_limit": 0},
   {"kind": "search", "used": 120, "limit": 0, "daily_used": 4, "daily_limit": 200}
 ]}
```

`kind` ∈ `profile`, `search`, `tailoring`, `letter`, `send`.

- **Crediti AI**: `tailoring` e `letter` costano 1 credito ciascuno e
  condividono lo stesso pool mensile (`free` = 3, `pack` = 5, `pass` = 40,
  configurabili da env). Il piano arriva da `profiles.plan` (default `free`).
  Nessun acquisto: i crediti extra si assegnano solo con
  `scripts/grant_credits.py` (evento `credit_grant` con crediti negativi).
- **Ricerca e invio**: gratuiti e senza tetto mensile; resta solo il tetto
  giornaliero anti-abuso (`limit: 0` significa "nessun tetto").
- **Profilo**: tetto mensile e giornaliero della beta.

Il controllo è server-side, prima del passo costoso; un retry con la stessa
`Idempotency-Key` non consuma due volte. A limite raggiunto l'involucro resta
lo stesso, con `limit`/`used` del contatore che ha bloccato la richiesta:

```json
{"error": {"code": "quota_exceeded",
           "details": {"kind": "tailoring", "limit": 3, "used": 3, "resets_at": "..."}}}
```

Se il database non risponde alla verifica, la rotta risponde `503
quota_unavailable` (fail-closed) invece di lavorare senza contatore.

## Invio candidatura

`POST /v1/applications/send` accetta anche `subject` (max 150),
`note` (max 1000) e `confirm_recipient_mismatch` (bool). Se il dominio del
destinatario non è quello dell'annuncio la risposta è `422
recipient_domain_mismatch` finché il client non invia
`confirm_recipient_mismatch: true`. `GET /api/jobs/{id}/contact` restituisce
`email_details`: per ogni email trovata, `domain_matches_job` dice se appartiene
al dominio dell'annuncio.

## Lista d'attesa

`POST /v1/waitlist` (pubblico) con `{"email", "consent": true, "terms_version"}`
risponde `204`. `consent: false` o un'email non valida sono `422`; il rate limit
è per IP (10/ora) e per email (3/giorno). La tabella conserva solo email,
consenso, versione dei termini e timestamp.

## Richieste demo per enti e scuole

`POST /v1/business/leads` (pubblico) accetta `organization`,
`organization_type` (`university`, `its`, `school`, `career_service`,
`nonprofit`, `agency`, `other`), `role`, `email`, `users_count`,
`authorization_number` (obbligatorio per `agency`), `message` e `consent`.
Risponde `204` senza corpo; `consent: false` o un'email non valida sono `422`.
Il rate limit è per IP (5/ora) e per email (2/giorno). La tabella
`business_leads` ha RLS senza policy: nessun client legge o scrive, solo la
service role. Non è un canale per inviare CV o dati di candidati.

## Errori LLM

`429 llm_rate_limited` (con `Retry-After`, ritentabile) quando il fornitore è
saturo, `422 llm_input_too_large` quando il prompt supera la finestra di
contesto. Il messaggio del fornitore non viene mai esposto.
