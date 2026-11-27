# Integrazione frontend ↔ backend

## Configurazione

`frontend/.env` (già previsto da `.env.example`):

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_USE_MOCKS=false
```

Con `VITE_USE_MOCKS=true` la UI usa `frontend/src/mocks/data.ts` e non chiama
nulla. `frontend/src/lib/api.ts` è l'unico punto di contatto.

Per la conferma email il backend richiede `AUTH_CONFIRM_REDIRECT_URL`
(default `http://127.0.0.1:5173/auth/conferma`) e `AUTH_PENDING_SECRET`
(fallback `CAPTCHA_SECRET`/service role). L'URL deve essere tra i redirect
consentiti nel progetto Supabase. Il progetto Supabase deve avere «Confirm
email» attivo.

## Due superfici, un solo backend

1. **`/api/...`** — compatibilità con il client attuale della UI
   (`frontend/src/lib/api.ts`). Risponde con i modelli di vista camelCase.
2. **`/v1/...`** — API canonica, documentata in `docs/api.md` e
   `docs/openapi.json`, da usare per le nuove funzionalità.

| Chiamata UI attuale | Backend |
|---|---|
| `GET /api/profile` | `profiles` + `profile_facts` → `{headline, facts[], preferences{targetRoles,…}}` |
| `GET /api/jobs/search?keywords&location&remote&salary_min&salary_currency&seniority&job_types&posted_within_days&sources&company&exclude_companies&exclude_keywords&skills&work_modes&limit` | run `search` → `{listings[], sources[], warnings[]}` |
| `GET /v1/search/filters` | proposta iniziale ricavata dal CV, persistita nelle preferenze |
| `PUT /v1/search/filters` | salva i filtri modificati dall'utente |
| `POST /v1/search/filters/regenerate` | rigenera la proposta dal profilo corrente |
| `GET /api/jobs/{id}` | `JobOut` con stipendio dichiarato e `match` dal ranking |
| `GET /api/cv/versions` | `cv_versions` → `{id,label,versionNo,status,jobId,content}` |
| `GET /api/cv/tailoring/{jobId}/changes` | proposta → lista diff `{section,adapted,reason,status}` |
| `GET /api/applications` | candidature + eventi, con `company`/`role` dall'annuncio |
| `GET /api/letters/{jobId}` | ultima lettera → `{content,tone,status,isMock}` |

## Autenticazione

Il backend si aspetta `Authorization: Bearer <access token Supabase>`. Il
frontend conserva la sessione in `localStorage` (`applyme.auth.session`), la
rinnova con il refresh token e `frontend/src/lib/api.ts` allega l'access token a
ogni chiamata. Su `401` la sessione viene cancellata e l'utente torna alla
schermata di accesso.

Pagine pubbliche: `/`, `/accedi`, `/iscriviti`, `/conferma-email` e
`/auth/conferma`. `/benvenuto` e tutte le pagine dell'app sono protette: senza
sessione si viene reindirizzati a `/accedi` conservando la destinazione
originale.

### Registrazione e conferma email

`POST /v1/auth/signup` richiede, oltre a nome, email e password:

| Campo | Obbligatorio | Note |
|---|---|---|
| `cookie_consent` | sì | consenso ai cookie necessari; senza, il backend risponde `validation_error` |
| `marketing_consent` | no | opt-in separato alle email di marketing; default `false` |
| `captcha_token` + `captcha_answer` | sì | challenge ottenuta da `GET /v1/auth/captcha` |

Il backend usa `POST /auth/v1/signup` di Supabase **senza** auto-conferma: il
progetto deve avere «Confirm email» attivo. La risposta è `201` con
`status: pending_confirmation`, `email` e `pending_token`; **non contiene alcuna
sessione**. La UI salva il pending token in `localStorage`
(`applyme.auth.pending-signup`) e porta a `/conferma-email`.

I consensi espressi prima della conferma non vengono scritti sull'account.
Viaggiano in un token firmato HMAC (`AUTH_PENDING_SECRET`, fallback
`CAPTCHA_SECRET`/service role) aggiunto al redirect Supabase
(`AUTH_CONFIRM_REDIRECT_URL?pending=…&email=…`). Il link inviato per email porta
a `/auth/conferma`, che chiama `POST /v1/auth/confirm` con il `token_hash` o con i
token presenti nel fragment. Solo dopo la verifica Supabase il backend scrive
`marketing_consent`, `cookie_consent_at` e `marketing_consent_at` nei
`user_metadata` e in `profiles.preferences`.

Un link scaduto o già usato risponde `400 confirmation_invalid`; la pagina
mostra l’errore e permette di richiedere un nuovo invio. Un account non
confermato non riceve sessioni: il login risponde `403 email_not_confirmed` e la
pagina di accesso mostra il messaggio con il pulsante «Invia di nuovo il link»
(`POST /v1/auth/resend`).

In sviluppo, se il mailer Supabase risponde `over_email_send_rate_limit`, è
possibile impostare `AUTH_SIGNUP_ADMIN_FALLBACK=true`: il backend crea comunque
un utente **non confermato** via admin API e la pagina di attesa lo segnala
(`email_sent: false`). I consensi restano nel pending token e vengono applicati
solo dopo la conferma; il link può essere ottenuto con `generate_link`. Questa
modalità va lasciata disattivata in produzione.

Il CAPTCHA è aritmetico e firmato HMAC dal backend: è una barriera anti-abuso
leggera, **non** un servizio CAPTCHA di livello produzione. Il token scade dopo
`CAPTCHA_TTL_SECONDS` (default 600). La verifica avviene sempre server-side e
richiede `CAPTCHA_SECRET` oppure `SUPABASE_SERVICE_ROLE_KEY`.

Tutti gli endpoint `/v1/auth/*` hanno un rate limit per IP
(`AUTH_RATE_LIMIT_PER_MINUTE`, default 30 in 60 secondi). Oltre la soglia
rispondono `429 rate_limited` con `Retry-After` e lo stesso envelope degli altri
errori. Il limite è in memoria: in un deployment multi-istanza serve un limiter
condiviso.

Il banner cookie usa `localStorage` (`applyme:cookie-consent`) e offre «Accetta
tutti» / «Solo necessari». La scelta cookie del banner è distinta dall'opt-in
marketing della registrazione.

`GET /health` e `GET /v1/admin/config` sono pubblici e servono a mostrare lo
stato dell'integrazione (per esempio "provider LLM: fake").

## Stipendi dichiarati e affinità

Nemmeno le risposte canoniche `/v1/search`, `/v1/jobs` e `/v1/jobs/{id}`
espongono `salary_estimate`: mostrano solo la retribuzione dichiarata dalla
fonte. Il compat `/api/jobs/search` e `/api/jobs/{id}` fa lo stesso e aggiunge il
blocco `match` (`score`, `rank`, `reasons`, `breakdown`). La lista è ordinata dal
backend per punteggio decrescente. Il calcolo è deterministico e usa profilo,
competenze, titolo, località, freschezza e seniority; le stime salariali non
incidono.

## Stati del flusso

| Stato run | UI |
|---|---|
| `awaiting_selection` | lista risultati: l'utente sceglie un annuncio |
| `tailoring` / `awaiting_review` | schermata di diff con accetta/rifiuta per modifica |
| `letter` / `awaiting_approval` | lettera bloccata finché la versione CV non è `approved` |
| `failed` | mostrare `error_code`; `POST /v1/runs/{id}/resume` per riprovare |

## Ordine di integrazione consigliato

1. `PUT /v1/profiles/me` + `GET /v1/profiles/me` (nessun LLM).
2. `GET /v1/jobs` e `GET /v1/jobs/{id}` (catalogo, nessun LLM).
3. `POST /v1/search` (richiede service role per scrivere il catalogo).
4. `POST /v1/tailorings` → `accept` → `POST /v1/cv/versions/{id}/approve`.
5. `POST /v1/letters` → `approve`.

## Gap dichiarati

- Il caricamento CV è collegato: `/cv/upload-url` → PUT firmato → `/cv/documents`
  → `/cv/documents/{id}/parse`, verificato end-to-end il 2026-11-27.
- I `content` dei CV sono prodotti dal PDF Agent e mappati in
  `frontend/src/types` (`CvContent`), allineati al contratto del servizio.
- L'anteprima PDF resta un download: non c'è un viewer inline.
- L'invio email reale non è configurato: in locale si usa un SMTP mock e la
  conferma Supabase può richiedere `generate_link` dall'admin API.
- Il CAPTCHA locale non sostituisce un CAPTCHA gestito per un sito pubblico.
- Il rate limit auth è per processo, non distribuito tra istanze.
- Non esiste ancora una schermata per revocare l'opt-in marketing dopo la
  conferma.
