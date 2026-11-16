# Task 2 — ApplyMe PDF Agent

## Ruolo
Sei Claude Sonnet 5.5 (free), responsabile della ricerca tecnica iniziale e dello sviluppo del sottosistema PDF in `/PDF_Agent`. Prima di iniziare, leggi per intero `README.md` creato dal primo agente, poi ispeziona la struttura corrente e le convenzioni già adottate. Non sovrascrivere lavoro altrui.

## Fase 1: analisi prima del codice
Valuta come un agente AI avviato da una web app e invocato tramite API LLM possa operare su PDF senza una macchina fisica dedicata e senza dipendere da un MCP locale. Confronta opzioni pratiche e gratuite/open source per estrazione testo, OCR, parsing layout, modifica e generazione PDF, esecuzione in worker/serverless/container e passaggio sicuro dei file. Considera limiti di dimensione, scansioni, font/layout, latenza, memoria, privacy e costi operativi. Verifica le affermazioni su documentazione primaria aggiornata se hai accesso alla ricerca; se non puoi verificarle, dichiaralo e marca le ipotesi. Non inviare documenti CV reali a servizi esterni durante la ricerca.

Proponi un’architettura concreta che sia gratuita o a costo zero per i primi test locali, rapida e sicura, ma che possa essere messa online. Spiega chiaramente che un LLM da solo non conserva né modifica fedelmente il layout del PDF: separa estrazione, rappresentazione strutturata, generazione/reimpaginazione, rendering di controllo e revisione umana. Definisci come il backend principale chiamerà il servizio PDF e come riceverà output, errori e stato.

## Fase 2: implementazione
Dopo aver registrato la decisione tecnica e i suoi trade-off nel README della sottocartella (e, se necessario, aver proposto al root README solo integrazioni compatibili), implementa il sistema dentro `/PDF_Agent`. Scegli Python salvo incompatibilità motivata. Mantieni il sottosistema autonomo, documentato e facile da integrare.

Requisiti funzionali:
- accettare upload controllati di PDF e, se pratico, formati CV aggiuntivi;
- estrarre testo e struttura con riferimenti a pagina/sezione, rilevare PDF scansionati e usare OCR solo quando necessario;
- produrre uno schema normalizzato del CV, preservando i dati originali e la provenienza;
- accettare una proposta di modifica strutturata legata a un annuncio e restituire un nuovo documento candidato senza sovrascrivere l’originale;
- generare anteprima/render e segnalare problemi di layout o contenuto per revisione;
- distinguere parsing incerto da dato mancante, e consentire correzioni manuali;
- esporre un’interfaccia di servizio/API o CLI documentata per il backend.

Requisiti di sicurezza e privacy:
- validare tipo reale, dimensione e contenuto; generare nomi interni non controllati dall’utente; proteggere da PDF malevoli, path traversal e risorse eccessive;
- minimizzare conservazione e log dei dati personali; non scrivere CV nei log;
- usare storage temporaneo e pulizia configurabile; non rendere pubblici i file;
- non inserire chiavi API nel repository; prevedere `.env.example` e configurazione via ambiente;
- documentare limiti e confini di fiducia.

## Coordinamento e consegna
Non modificare UI o schema DB centrale senza coordinamento: documenta il contratto d’integrazione e le eventuali migrazioni/interfacce richieste. Evita di modificare file fuori da `/PDF_Agent` salvo README condiviso strettamente necessario. Non assumere che la cartella sia vuota: verifica prima. Consegna implementazione, istruzioni di avvio, dipendenze, schema input/output, limiti noti e risultati delle verifiche eseguite. Non dichiarare verificato ciò che non hai eseguito.
