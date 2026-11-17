# Sicurezza di ApplyMe

Questa nota descrive le protezioni presenti nel codice e i loro limiti operativi.
Non è una garanzia di assenza di vulnerabilità.

## Credenziali demo

Gli account `candidato@applyme.it`, `azienda@applyme.it` e `admin@applyme.it`
esistono solo nel progetto Supabase di sviluppo. Ruota o elimina queste
credenziali prima di esporre il progetto a utenti reali; non riutilizzare le
password demo in produzione.

## Variabili solo backend

Restano nel processo API e non devono mai essere esposte al browser, a un build
Vite o a un repository pubblico:

- `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`;
- `GROQ_API_KEY`, `GEMINI_API_KEY`;
- `DATABASE_URL`;
- `SMTP_PASSWORD`, `SMTP_USERNAME`, `MAIL_FROM`;
- `CAPTCHA_SECRET`, `AUTH_PENDING_SECRET`.

`VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` (chiave publishable), `VITE_API_BASE_URL`
e `VITE_BUSINESS_PORTAL_URL` sono invece valori pubblici del client. La chiave
publishable non autorizza operazioni privilegiate; la service role sì, quindi
non va mai in `VITE_*`.

## CAPTCHA locale

Il CAPTCHA è una verifica aritmetica firmata con HMAC e non contiene la risposta
in chiaro nel token. Non sostituisce un provider anti-bot gestito (Turnstile,
hCaptcha): per un sito pubblico ad alto traffico aggiungi un provider e un rate
limit condiviso.

## Rate limit in-process

I limiti sono locali al processo API. Con più istanze servono un limiter
condiviso (Redis) davanti al servizio.

| Protezione | Limite predefinito |
| --- | --- |
| Autenticazione per IP | 30 richieste / 60 s |
| Login per email | 10 tentativi / 15 min, reset dopo login riuscito |
| Ricerca per utente | 20 richieste / 60 s |
| LLM, tailoring, lettere, parsing | 10 richieste / 60 s |
| Upload CV per utente | 20 richieste / 60 s |
| Invio candidatura per utente | 5 richieste / 60 s |
| Fonti esterne | 12 richieste / 60 s |
| Matching business per utente | 20 richieste / 60 s |

Le risposte `429` includono `Retry-After`. I limiter per utente sono applicati a
ricerca, tailoring, lettere, parsing PDF, upload e invio candidature.

## Logout e access token

Il logout revoca la sessione Supabase e inserisce l'access token in una denylist
in-process fino alla sua scadenza. Senza questa denylist un JWT già emesso
resterebbe valido fino a `exp`. La denylist è locale al processo: con più istanze
API va sostituita con uno store condiviso (Redis) per propagare la revoca.

Il token resta anche in `localStorage` nel client. Per eliminare questo residuo
serve un passaggio separato a cookie HttpOnly con protezione CSRF.

## URL, redirect e contenuti

Il backend accetta link profilo solo `http`/`https`, senza credenziali incorporate
e con una lunghezza massima; valori come `javascript:`, `data:` o URL con
`user:password@` vengono rifiutati in scrittura con `422`.

Il frontend usa `safeExternalUrl` su profilo, annunci, CV e portale aziende:
un link non valido viene mostrato come testo semplice e non come ancora
cliccabile. I link esterni validi usano `rel="noopener noreferrer"`.

Il redirect dopo il login passa da `safeInternalPath`, che accetta solo path
same-origin e rifiuta `//` e `/\` (e i valori non stringa), tornando a
`/profilo`.

## Header e CSP

L'API aggiunge a ogni risposta:

- `X-Content-Type-Options: nosniff`;
- `X-Frame-Options: DENY`;
- `Referrer-Policy: no-referrer`;
- `Permissions-Policy` con camera, microfono e geolocalizzazione disabilitati;
- `Cross-Origin-Opener-Policy: same-origin`;
- `Cross-Origin-Resource-Policy: same-origin`;
- `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'; base-uri 'none'`
  sulle risposte JSON (le pagine `/docs` hanno una CSP compatibile con la
  documentazione interattiva).

`Strict-Transport-Security` viene inviato solo quando `APP_ENV` è `production`.

Il build frontend inietta una CSP e `referrer=no-referrer` come `<meta>` in
`index.html` (il dev server resta invariato) e scrive nell'output di build anche
due file di configurazione per gli host statici:

- `_headers`, letto da Netlify e Cloudflare Pages;
- `.htaccess`, per Apache (`Header always set`, richiede `AllowOverride FileInfo`).

Entrambi sono generati da `vite.config.ts` a ogni build e dichiarano gli stessi
header dell'API, con la CSP completa del sito:

- `X-Content-Type-Options: nosniff`;
- `X-Frame-Options: DENY`;
- `Referrer-Policy: no-referrer`;
- `Permissions-Policy: camera=(), microphone=(), geolocation=()`;
- `Cross-Origin-Opener-Policy: same-origin`;
- `Cross-Origin-Resource-Policy: same-origin`;
- `Strict-Transport-Security: max-age=31536000; includeSubDomains`;
- `Content-Security-Policy: default-src 'self'; script-src 'self';
  style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:;
  font-src 'self' data:; connect-src 'self' https://*.supabase.co;
  frame-ancestors 'none'; base-uri 'self'; form-action 'self';
  object-src 'none'`.

`connect-src` aggiunge l'origine di `VITE_API_BASE_URL` sul frontend consumer e
quelle di `VITE_BUSINESS_API_URL`/`VITE_AUTH_API_URL` sul portale aziende,
quando il backend non è servito dallo stesso host. Con questi file la CSP arriva
come header e `frame-ancestors` diventa efficace: in un `<meta>` i browser lo
ignorano.

Restano scoperti gli host che non leggono i file: GitHub Pages non consente
header personalizzati, nginx e IIS vanno configurati sul server, `vite preview`
ignora `_headers` e serve il sito senza questi header.

Per GitHub Pages esiste `npm run build:pages`: usa la base `/ApplyMe/`, scrive
`404.html` (fallback delle route gestite dal BrowserRouter) e `.nojekyll`, e non
emette `_headers`/`.htaccess`, che quell'host ignora. Il sito su GitHub Pages
non ha header HTTP di sicurezza: resta valida solo la CSP nel meta tag.

## Dipendenze e audit

`npm audit` segnala 5 vulnerabilità `high` su frontend e portale aziende, tutte
riconducibili alla stessa advisory: `picomatch` fino alla 4.0.7, ReDoS tramite
extglob ripetuti (CVE-2026-112366), raggiungibile attraverso
`tinyglobby`/`fdir`/`vite`.

- La 4.0.7 è l'ultima versione pubblicata: non esiste ancora una release corretta,
  quindi nessun `overrides` può risolvere l'advisory.
- `npm audit --omit=dev` riporta 0 vulnerabilità e `picomatch` non compare in
  `dist`: è una dipendenza di build, non codice servito al browser.
- Il solo fix proposto da npm è il downgrade a `vite` 6.2.7 (major, breaking):
  non è applicato perché non rimuove il pacchetto vulnerabile e romperebbe
  Vite 8 con `@vitejs/plugin-react` 6.

Ricontrollare con `npm audit` in entrambi i frontend quando `picomatch` pubblica
una 4.0.8 o successiva, e aggiornare a quel punto.

## Dati dei visitatori

Il tutorial usa un UUID casuale in `localStorage` e un flag di completamento.
Non legge MAC address (non disponibile nel browser) né IP. Per statistiche
aggregate usare un servizio privacy-friendly o una tabella Supabase con ID
anonimo e consenso esplicito.

## Migrazioni e stato

Le migrazioni consumer `0001-0010` risultano applicate. Le migrazioni business
`0001-0004` e la policy `0011_idempotency_keys_deny.sql` non sono applicate nel
progetto Supabase attuale; senza `DATABASE_URL` o accesso SQL non vanno
ritentate. Il portale business risponde `503 business_schema_missing` finché lo
schema non esiste.

## Segnalazioni

Non inserire chiavi o token in issue, commit o screenshot. Ruota subito una
chiave se viene esposta e controlla i log del provider.
