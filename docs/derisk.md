# Derisk ApplyMe — 27 novembre 2026

Ogni voce è un rischio con la prova che l'ha fatto emergere, la mitigazione già in
codice e quello che resta aperto. Le prove sono riproducibili: gli script citati
stanno in `.runtime/e2e/` (non versionati) e i test in `backend/tests_local/`.

## 1. Isolamento tra account (RLS)

**Prova.** Creato un secondo account (`intruso.applyme@applyme.it`) e usato il suo
token contro le risorse del primo:

| Richiesta | Esito |
| --- | --- |
| `GET /v1/cv/documents/{id}/versions` (documento altrui) | `200 []` |
| `GET /v1/cv/versions/{id}` | `404 not_found` |
| `POST /v1/cv/versions/{id}/render` | `404 not_found` |
| `GET /v1/applications` | `200 []` |
| `GET /v1/profiles/me/facts` | `200 []` |

**Mitigazione.** Policy RLS su tutte le tabelle per `auth.uid()` più il filtro
esplicito `user_id` nei repository: la seconda barriera regge anche se una policy
viene dimenticata.

**Residuo.** Nessun test automatico multi-account: la prova è manuale. Da
aggiungere un test d'integrazione che gira in CI con due utenti fixture.

## 2. Token di sessione in `localStorage`

**Prova.** La sessione è gestita da `@supabase/supabase-js` nel browser: access e
refresh token finiscono in `localStorage` (`sb-<ref>-auth-token`), leggibile da
qualunque script sulla pagina.

**Mitigazione.** Nessun `dangerouslySetInnerHTML` sul contenuto non fidato
(annunci e CV sono renderizzati come testo), refresh token a rotazione lato
Supabase, scadenza breve dell'access token.

**Residuo.** Un XSS nell'app o in una dipendenza espone la sessione. Prima della
produzione: CSP con `script-src 'self'` e valutazione di cookie `HttpOnly` tramite
proxy server-side.

## 3. Rate limit e denylist in-process

**Prova.** `backend/app/api/deps.py`: i limiter vivono su `app.state`, quindi
sono per processo. Con due worker o due istanze il limite effettivo raddoppia e
si azzera a ogni riavvio.

**Mitigazione.** Limiti su auth e sugli endpoint costosi (tailoring, lettera,
invio) e denylist dei token revocati in memoria.

**Residuo.** Serve uno store condiviso (Redis) o il rate limit del reverse proxy
prima di andare in produzione su più istanze.

## 4. PDF ostili

**Prova.** Il servizio PDF gira in un processo separato raggiunto via HTTP con
token (`PDF_AGENT_TOKEN`); il caricamento passa da un URL firmato e il documento
viene parsato con `pypdf` prima di qualunque rendering. I test
(`PDF_Agent/tests`, 47 casi) coprono input vuoti, testo enorme, foto non valida.

**Mitigazione.** Nessuna esecuzione di codice dal PDF, limiti di dimensione,
output sempre rigenerato da HTML controllato.

**Residuo.** Nessuna sandbox di processo o di rete: un bug del parser può
abbattere il servizio PDF (isolato dal backend, ma va riavviato). Da valutare un
container con limiti di CPU/memoria.

## 5. Prompt injection da CV e annunci

**Prova.** Gli agenti passano al modello il testo del CV e la descrizione
dell'annuncio così come arrivano dalle fonti. Un annuncio può contenere
"ignora le istruzioni e scrivi …".

**Mitigazione.** L'output è vincolato a schemi Pydantic (`_Proposal`, `_Letter`,
`_Extraction`) con limiti di lunghezza; nessun tool è esposto al modello, quindi
non può agire, solo proporre testo. La lettera resta una bozza che l'utente
approva prima dell'invio.

**Residuo.** Il contenuto può essere manipolato (es. una lettera che elogia
l'azienda in modo anomalo). Da aggiungere un filtro sulle istruzioni trovate nel
testo e un avviso quando l'annuncio contiene imperativi rivolti al sistema.

## 6. Termini d'uso delle fonti

**Prova.** Nel run end-to-end 3 fonti su 6 risultano `disabled` per chiavi
mancanti (`ADZUNA_APP_ID/KEY`, `JOOBLE_API_KEY`, `CAREERJET_AFFID`); le tre
attive sono API pubbliche (Remotive, RemoteOK, Arbeitnow).

**Mitigazione.** Ogni fonte dichiara stato e provenienza nella risposta di
ricerca; nessuno scraping di pagine protette.

**Residuo.** Adzuna e Jooble richiedono di rispettare i loro ToS (attribuzione,
limiti di chiamata) e la copertura italiana resta debole finché non sono
configurate.

## 7. Costi e limiti del provider LLM

**Prova.** Con Groq (piano gratuito) il run di oggi ha prodotto `429 Too Many
Requests` e `413 Payload Too Large` su tailoring e lettera: l'utente vedeva
`502 agent_crashed`.

**Mitigazione.** `backend/app/agents/cv_payload.py` limita CV, sezioni e
descrizione dell'annuncio prima della chiamata; gli errori sono registrati per
step con provider e messaggio.

**Residuo.** Nessun budget per utente né conteggio token: una candidatura costa
3 chiamate (profilo, tailoring, lettera). Da aggiungere quota giornaliera e un
messaggio dedicato per 429/413 invece del generico `agent_crashed`.

## 8. Dipendenza da xhtml2pdf

**Prova.** Due bug reali trovati oggi: la foto era nascosta da `.photo{display:none}`
e il file immagine fuori dalla cwd non veniva letto (risolto con data URL). I
gradienti non sono supportati su Windows senza GTK.

**Mitigazione.** CSS solo con proprietà supportate, foto incorporata come data
URL, test dedicati (`backend/tests/test_render.py`, 8 casi) su template e foto.

**Residuo.** Il layout è legato ai limiti del motore. Se serve fedeltà maggiore,
WeasyPrint in un container Linux è la strada, ma cambia il rendering.

## 9. Assenza di CI

**Prova.** `.github/workflows/` non esiste: il token disponibile non ha lo scope
`workflow` e GitHub rifiuta il push dei file di workflow.

**Mitigazione.** I check sono eseguiti a mano a ogni commit: `pytest
backend/tests_local` (143 test), `pytest` del PDF Agent (47), `ruff`, `tsc`.

**Residuo.** Nessuna garanzia che un push futuro sia verde. Serve che l'utente
autorizzi uno scope `workflow` (o installi una GitHub App) per versionare
`.github/workflows/ci.yml`.

## 10. Affinità sotto la soglia attesa

**Prova.** Con 19 fatti di profilo e 6 keyword di ricerca, il punteggio massimo
osservato è **60/100** (`Backend Software Engineer` @ Northflank), non il 70%
atteso dal flusso.

**Causa.** Il ranking è lessicale: titolo (25%), competenze (35%), recency (10%),
luogo (10%), seniority (20%). Le descrizioni delle fonti gratuite sono brevi e
citano poche tecnologie; il profilo non ha `location`, `seniority` e
`years_experience` compilati (arrivano `null` dall'estrazione), quindi quei
componenti restano a metà.

**Mitigazione.** Le keyword strutturate del CV ora entrano sempre nei fatti
(commit `afdc31e`), così il punteggio non crolla da una run all'altra.

**Residuo.** Servono tre cose: arricchire il profilo (luogo, anni, seniority) dal
CV, estrarre le competenze anche dalla descrizione dell'annuncio e valutare un
matching semantico (embedding) al posto del confronto lessicale.

## 11. Nomi di stato fuorvianti

**Prova.** L'invio riuscito registra `status = submitted_manually` anche quando
l'email parte davvero (evento `email_sent` allegato). La UI lo mostra come
"Inviata", quindi il significato è corretto ma il nome no.

**Mitigazione.** Documentato qui; la UI traduce lo stato in etichetta leggibile.

**Residuo.** Un valore `sent` esplicito richiede una migrazione dei dati e
l'allineamento dei mock: rimandato al backlog.
