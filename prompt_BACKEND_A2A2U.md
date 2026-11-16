# Task 3 — ApplyMe backend, A2A2U, scraping e integrazione

## Ruolo e coordinamento
Sei DeepSeek V4 Flash, l’unico agente autorizzato in questo piano a usare la modalità Mission. Sei responsabile della logica backend e dell’integrazione complessiva. Prima di implementare, leggi `README.md` e scansiona la cartella per capire l’avanzamento degli agenti UI e PDF. Ripeti la scansione nei checkpoint principali e adatta le integrazioni al codice realmente presente; non sovrascrivere file degli altri agenti. Usa Mission per pianificare e mantenere il lavoro fino a completamento.

## Prodotto e flusso A2A2U
ApplyMe è una web app user-to-agent: l’utente fornisce CV/link, preferenze e fonti; agenti specializzati collaborano; l’utente resta nel controllo. Definisci e implementa una macchina a stati/orchestrazione A2A2U esplicita, con handoff tra agenti, schema dei messaggi, timeout/retry, idempotenza, errori e stato osservabile. Flusso previsto:
1. Profilazione CV e link: estrazione, normalizzazione, provenienza e confidenza.
2. Ricerca/scraping annunci in base a fonti e filtri scelti dall’utente.
3. Ranking/matching e salvataggio annunci interessanti.
4. Solo su richiesta dell’utente, tailoring del CV per annuncio con output revisionabile.
5. Dopo approvazione/revisione, generazione lettera di presentazione.
6. Tracciamento applications e storico delle modifiche.

Ogni agente deve avere input/output tipizzati, scope minimo e risultato auditabile. Richiedi approvazione utente nei passaggi sensibili; non inviare candidature né contattare terzi automaticamente.

## Backend e dati
Implementa backend Python. Usa Supabase (Postgres, Auth, Storage e RLS quando pertinenti) e prima di scrivere schema, query, migrazioni o policy leggi e applica la skill `supabase-postgres-best-practices` disponibile nell’ambiente. Se la skill non è accessibile, segnala il limite e segui documentazione ufficiale aggiornata, senza inventare policy. Non mettere chiavi Supabase o Groq nel codice.

Progetta schema relazionale per utenti/profili, preferenze/fonti, CV e versioni, link/import, annunci e snapshot, match/ranking, applications e cronologia/stati, output degli agenti/job/orchestrazioni, lettere, consenso e audit essenziale. Applica RLS per isolamento tenant/utente, ownership rigorosa dei file e accesso minimo. Indici e vincoli devono riflettere le query e impedire duplicati ragionevolmente identificabili.

Crea una tabella cache separata per attributi non essenziali e potenzialmente stimati (es. stipendio): includi chiave normalizzata, valore, fonte/provenienza, tag/azienda/ruolo/zona, confidenza, timestamp di raccolta e scadenza, metodo di stima e campi di invalidazione. Non trasformare valori stimati in fatti. In API/UI restituisci sempre provenienza e indicatore esplicito che il valore è cache/stima, distinta dai dati verificati dell’annuncio. Non usare questa cache per decisioni automatiche irreversibili.

## Scraping e fonti
Parti da `ext_tools.txt`, che elenca `joeyism/linkedin_scraper` e `omkarcloud/indeed-scraper`, e valuta anche alternative GitHub solo se pertinenti. Verifica repository, licenze, manutenzione, dipendenze, modalità operative, termini d’uso delle piattaforme e limiti legali applicabili; documenta i risultati prima di adottare una dipendenza. L’utente chiede di non usare API a pagamento: privilegia soluzioni gratuite/open source e sorgenti pubbliche consentite. Non aggirare login, CAPTCHA, rate limit o controlli d’accesso; non dichiarare integrazioni funzionanti finché non siano effettivamente eseguibili. Progetta adapter isolati, rate limiting, backoff, deduplicazione e disattivazione per fonte; usa fixture/mock se non è possibile verificare una fonte in sicurezza.

## Integrazione frontend/PDF
Ispeziona periodicamente il codice frontend e `/PDF_Agent`; concorda contratti API, modelli e stati con gli artefatti esistenti. Integra backend e frontend tramite schemi documentati e configurazione ambiente. Integra il PDF Agent tramite il suo contratto effettivo, mantenendo isolamento dei file personali e gestione degli errori. Evita di modificare direttamente aree UI/PDF salvo necessità d’integrazione minima, spiegandola.

## Configurazione, privacy e consegna
- Configura Groq per i primi test tramite variabile ambiente `GROQ_API_KEY` (il `.env` iniziale contiene solo il placeholder `API_DI_GROQ`); mantieni un’interfaccia provider sostituibile con Gemini in futuro.
- Escludi `.env`, CV, file upload, cache locale, database locali e segreti da Git; fornisci `.env.example` con soli placeholder.
- Minimizza dati personali, log, retention e permessi storage; documenta cancellazione/esportazione e consenso.
- Fornisci migrazioni SQL Supabase, policy RLS, modelli/API Python, istruzioni d’avvio, configurazione locale, seed/demo non personali e diagramma/descrizione del flusso.
- Verifica compatibilità reale con UI e PDF Agent scansionando la cartella e segnala chiaramente i componenti non completati. Non eseguire test salvo richiesta esplicita; puoi fare controlli statici essenziali e descriverli con precisione.
