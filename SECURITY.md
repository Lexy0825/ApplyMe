# Sicurezza di ApplyMe

## Credenziali demo

Gli account `candidato@applyme.it`, `azienda@applyme.it` e `admin@applyme.it`
esistono solo nel progetto Supabase di sviluppo. Ruota o elimina queste
credenziali prima di esporre il progetto a utenti reali; non riutilizzare le
password demo in produzione.

## CAPTCHA locale

Il CAPTCHA è una verifica aritmetica firmata con HMAC e non contiene la risposta
in chiaro nel token. Non sostituisce un provider anti-bot gestito (Turnstile,
hCaptcha): per un sito pubblico ad alto traffico aggiungi un provider e un rate
limit condiviso.

## Rate limit

I limiti per IP, per email e per utente sono in-process. Con più istanze API
servono un limiter condiviso (Redis) davanti al servizio. I limiti proteggono
soprattutto le operazioni costose: ricerca, tailoring, lettere, parsing PDF e
invio candidature.

## Logout e access token

Il logout revoca la sessione Supabase e inserisce l'access token in una denylist
in-process fino alla sua scadenza. Senza questa denylist un JWT già emesso
resterebbe valido fino a `exp`. La denylist è locale al processo: con più istanze
API va sostituita con uno store condiviso (Redis) per propagare la revoca.

## Dati dei visitatori

Il tutorial usa un UUID casuale in `localStorage` e un flag di completamento.
Non legge MAC address (non disponibile nel browser) né IP. Per statistiche
aggregate usare un servizio privacy-friendly o una tabella Supabase con ID
anonimo e consenso esplicito.

## Segnalazioni

Non inserire chiavi o token in issue, commit o screenshot. Ruota subito una
chiave se viene esposta e controlla i log del provider.
