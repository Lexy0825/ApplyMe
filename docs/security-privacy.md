# Sicurezza, privacy e dati personali

## Autenticazione e autorizzazione

- **JWT Supabase verificato** in `core/security.py`: chiavi da JWKS
  (`/auth/v1/.well-known/jwks.json`, cache 300 s) con fallback HS256
  (`SUPABASE_JWT_SECRET`). `aud` deve essere `authenticated`, `sub` deve essere
  un UUID, `exp` obbligatorio, leeway 10 s.
- `user_id` proviene **solo** dal token verificato. Nessun endpoint accetta
  `user_id` dal body o dai query params.
- **Doppia difesa**: le letture/scritture utente usano il client con il JWT
  dell'utente (RLS in Postgres); il service role è riservato a orchestrazione e
  catalogo, sempre con `user_id` dal token.
- RLS abilitata su tutte le tabelle utente; policy `(select auth.uid()) = user_id`
  con `with check` per le scritture. Le tabelle di riferimento sono in sola
  lettura per `authenticated`.

## File e Storage

- Bucket `cv-uploads` **privato**, limite 8 MiB, solo `application/pdf`.
- Percorso `{user_id}/{document_id}/{filename}`; policy su
  `storage.foldername(name)[1] = auth.uid()::text`.
- L'upload va dal browser a Storage con URL firmato a scadenza: il backend non
  fa da proxy per i byte in ingresso.
- La cancellazione di un documento esegue soft delete + rimozione dell'oggetto.
- La validazione del contenuto PDF avviene nel PDF Agent (magic bytes,
  dimensione, sanitizzazione), non nel backend.

## Dati personali

- **Minimizzazione**: si conservano CV, versioni, lettere e candidature perché
  sono il prodotto; non si conservano dati non professionali (età, stato civile,
  salute) e i prompt lo vietano esplicitamente.
- **Log**: formattatore JSON con redazione per chiave (`cv_text`, `content`,
  `description`, `payload`, `email`, `token`, `secret`, `authorization`, …).
  Gli access log di uvicorn sono disattivati (conterrebbero query string).
- **Audit**: `audit_log` registra azione, entità e identificativi; **non** i
  payload.
- **Retention**: nessuna cancellazione automatica; l'utente può esportare
  (`GET /v1/privacy/export`) e cancellare tutto (`POST /v1/privacy/purge`).
  Le candidature e i CV restano finché l'utente non li elimina.
- **Consenso**: `profiles.consent_store_cv` e `consent_contact` sono campi
  espliciti, non dedotti. Alla registrazione il consenso ai cookie necessari è
  obbligatorio, mentre l'opt-in alle email di marketing è separato e unchecked
  di default. Fino alla conferma email i consensi restano in un token firmato
  HMAC e **non** vengono scritti sull'account: solo `/v1/auth/confirm`, dopo la
  verifica Supabase, aggiorna `user_metadata` e `profiles.preferences` con i
  timestamp. Il marketing non è mai dedotto dal consenso cookie.
- **Conferma email**: la registrazione usa il signup pubblico Supabase senza
  auto-conferma. Un account non confermato non riceve sessioni: login e refresh
  controllano `email_confirmed_at` e rispondono `email_not_confirmed`.
- **CAPTCHA**: challenge aritmetico firmato HMAC, verificato server-side e con
  scadenza. È una mitigazione anti-abuso leggera, non una prova che l'utente sia
  umano.
- **Rate limit auth**: sliding window per IP su `/v1/auth/*`, 30 richieste al
  minuto di default; risposta `429 rate_limited` con `Retry-After`.
- **Token pending consensi**: firmato con `AUTH_PENDING_SECRET` (fallback
  `CAPTCHA_SECRET`/service role), contiene email, nome e flag di consenso, con
  TTL di 7 giorni; non contiene password né token Supabase.

## Segreti

- Nessuna chiave nel codice né in Git. `.env` è ignorato; `.env.example` contiene
  solo placeholder.
- Variabili: `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`,
  `SUPABASE_JWT_SECRET`, `CAPTCHA_SECRET`, `AUTH_PENDING_SECRET`,
  `AUTH_CONFIRM_REDIRECT_URL`, `GROQ_API_KEY`, `PDF_AGENT_TOKEN`.
- Le password non transitano né vengono conservate dal backend: la creazione
  dell'utente e il login usano Supabase Auth. La service role resta solo
  server-side.
- `SUPABASE_SERVICE_ROLE_KEY` non deve mai raggiungere il frontend: il backend lo
  usa solo server-side.
- `GET /v1/admin/config` e `/health` espongono **solo booleani**.

## Superfici di rischio note

| Rischio | Mitigazione | Limite residuo |
|---|---|---|
| Prompt injection dal CV o dall'annuncio | output validato con Pydantic, nessuna esecuzione di azioni | il modello può comunque produrre testo fuorviante: la revisione umana è obbligatoria |
| SSRF verso il PDF Agent | URL da configurazione, non dall'utente | — |
| PDF malevoli | parsing delegato al servizio isolato senza credenziali DB | dipende dalle difese del PDF Agent |
| Abuso di costo LLM | tailoring/lettera solo su richiesta esplicita e con guardie | nessun rate limit per utente implementato |
| Registrazioni automatizzate | CAPTCHA aritmetico firmato, scadenza breve e rate limit per IP | il CAPTCHA non equivale a un servizio gestito; il limiter è per processo |
| Email non verificata alla registrazione | signup pubblico Supabase con «Confirm email»; login/refresh rifiutano `email_confirmed_at` nullo | dipende dall'impostazione del progetto Supabase |
| Consenso marketing senza double opt-in | checkbox separato, unchecked di default, timestamp salvato solo dopo la conferma | mancano email di conferma e unsubscribe automatico |
| Link di conferma scaduto/riusato | Supabase invalida il token; il backend risponde `confirmation_invalid` | l'utente deve richiedere un nuovo invio |
| Token pending consensi | HMAC, TTL 7 giorni, nessun dato segreto | se scade, la conferma riesce ma i consensi non vengono applicati |
| Fallback locale su rate limit email | `AUTH_SIGNUP_ADMIN_FALLBACK=true` crea solo utenti **non confermati**, senza consensi | da non usare in produzione; richiede delivery email reale |
| Rate limit fonti | token bucket per processo | non distribuito tra istanze |
| Thread non interrompibile al timeout | run marcato fallito | il thread upstream può sopravvivere fino al socket timeout |

## Cosa è stato verificato

Il flusso è stato provato in locale contro Supabase: signup pubblico senza
sessione e con utente non confermato; login bloccato con `email_not_confirmed`;
consumo di un link generato con `generate_link`; consensi assenti prima e
presenti in metadata/preferences dopo; token riusato con
`confirmation_invalid`; rate limit con `429 rate_limited` e `Retry-After`.
Nel browser sono stati provati la registrazione completa (fallback admin perché
il mailer era limitato), la pagina di attesa, il blocco di una route protetta, il
login non confermato e il reinvio, la conferma, il login dopo conferma e il
banner cookie.

Il delivery email Supabase può andare in `over_email_send_rate_limit`: in quel
caso la registrazione risponde 429, oppure in sviluppo usa il fallback admin
(utente non confermato, `email_sent: false`) e per i test si usa `generate_link`.
Non sono stati eseguiti test con due account distinti per verificare l'isolamento
RLS, né un test di sicurezza del PDF Agent. Le policy RLS restano controllate per
sintassi e coerenza.

## Fornitori e conservazione

| Fornitore | Dati | Note |
| --- | --- | --- |
| Supabase | profilo, CV, candidature, eventi d'uso, waitlist | Postgres con RLS per tabella; Storage privato per i PDF; Auth per le sessioni |
| Groq | testo del CV e descrizione dell'annuncio durante la generazione | nessuna conservazione lato ApplyMe; il fornitore non riceve email dell'utente nei prompt |
| SMTP di piattaforma | PDF e testo della lettera, email del destinatario | Reply-To = indirizzo confermato dell'utente, Sender = dominio ApplyMe |
| Hosting (container) | log applicativi | solo metriche e codici, nessun contenuto del CV |

Retention: le righe di `usage_events` servono al conteggio delle quote e si
possono aggregare dopo 13 mesi; `user_feedback` e `application_events` seguono
la vita dell'account; i PDF in `cv-uploads` vengono cancellati con la
cancellazione account (`POST /v1/privacy/purge`), che rimuove **tutto** il
prefisso `{user_id}/` e verifica l'esito prima di eliminare l'utente Auth. Backup:
snapshot giornalieri del database Supabase e nessun backup separato del bucket
(il contenuto è rigenerabile dai CV caricati). `scripts/sweep_orphan_storage.py`
trova oggetti rimasti senza utente Auth.
