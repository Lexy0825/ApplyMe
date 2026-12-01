# Scoring e AI Act: classificazione, obblighi e stato

Documento di lavoro per il fascicolo tecnico del matching aziendale. Non è
marketing e non è una certificazione: dice cosa il sistema è, cosa fa, cosa non
fa, e cosa manca prima del **2 dicembre 2027**.

Ultimo aggiornamento: 1 dicembre 2026.

---

## 1. Ambito e classificazione

Il prodotto ha due superfici con finalità diverse, e la distinzione è la prima
difesa:

| Superficie | Finalità | Classificazione |
| --- | --- | --- |
| Consumer (profilo, ricerca annunci, tailoring, lettera) | Aiuta la persona a preparare la propria candidatura | **Non** ricade nell'Allegato III: non valuta candidati per conto di un terzo |
| Business (`/business/v1`: posizioni, match run, shortlist, richieste di contatto) | Analizza e filtra candidature e valuta candidati per un'azienda | **Alto rischio**, Allegato III punto 4(a) |

Il punto 4(a) copre i sistemi destinati a essere usati per «analizzare e
filtrare candidature, valutare candidati». Il nostro matching fa esattamente
questo: prende i requisiti di una posizione, li confronta con profili, produce
un punteggio 0-100 e un ordinamento.

**L'art. 6(3) non ci salva.** L'esenzione per i compiti accessori o di
preparazione richiede che il sistema non esegua profilazione: qui la
profilazione è il prodotto (ogni candidato ha un punteggio individuale) e
l'output influenza materialmente la lettura delle candidature. Le deroghe
dell'art. 6(3) non si applicano quando il sistema effettua profilazione di
persone fisiche.

**Il fatto che nessun LLM decida il punteggio non cambia la classe.** Il
Regolamento classifica per finalità e contesto d'uso, non per tecnologia. La
deterministicità aiuta su trasparenza, accuratezza e riproducibilità (artt. 13,
15), non sull'ambito.

---

## 2. Ruoli

- **ApplyMe è provider** (art. 25): immette il sistema sul mercato con il
  proprio nome e marchio. Non può trasferire la qualifica al cliente.
- **L'azienda cliente, l'ateneo o l'agenzia è deployer** (art. 26): usa il
  sistema sotto la propria autorità, nomina la sorveglianza umana, informa i
  candidati e, se ente pubblico, esegue la valutazione d'impatto sui diritti
  fondamentali (art. 27).
- Il contratto e il DPA devono dire questo in modo esplicito. Non esiste una
  formula in cui "decide l'HR" ci rende fornitori neutri.

---

## 3. Cosa il sistema non fa

Vincoli di prodotto, non clausole:

- nessun riconoscimento delle emozioni o degli stati psicologici (divieto
  art. 5, in vigore dal 2 febbraio 2025 nei contesti di lavoro);
- nessun social scoring e nessuna valutazione di affidabilità;
- nessuno scarto automatico: il sistema non rifiuta candidati;
- nessuna inferenza di categorie particolari (art. 9 GDPR) da CV, foto o
  profili social;
- nessun addestramento di modelli sui dati dei candidati;
- nessun contatto diretto: il nome e l'email compaiono solo dopo che la persona
  accetta una richiesta di contatto.

---

## 4. La formula di scoring

Il punteggio è deterministico: stessi input, stesso output, nessun modello
linguistico nel calcolo.

| Componente | Peso | Cosa misura |
| --- | ---: | --- |
| Competenze | 35% | quante competenze richieste compaiono nel profilo |
| Ruolo | 25% | corrispondenza fra famiglie di ruolo e titolo |
| Seniority | 15% | fascia del profilo contro quella richiesta |
| Località e modalità | 10% | sede o lavoro da remoto compatibili |
| Attività recente | 10% | quanto è recente l'ultimo aggiornamento |
| Lingue | 5% | lingue richieste presenti nel profilo |

Ogni run salva `requirements_hash`, i pesi usati e la versione dello schema: un
cambio futuro dei pesi non riscrive i punteggi storici. Il breakdown è esposto
all'azienda componente per componente, con una spiegazione leggibile. Lo
stipendio **non** entra nel punteggio.

Vincoli obbligatori (must-have) e pre-filtro sono applicati prima del calcolo e
i conteggi di ogni stadio sono restituiti con la run (`stage_counts`,
`prefilter_count`, `scored_count`): si può ricostruire perché un profilo non è
comparso.

---

## 5. Obblighi e copertura

| Articolo | Obbligo | Stato | Come |
| --- | --- | --- | --- |
| 9 | Sistema di gestione del rischio | Parziale | Registro dei rischi in questo documento (§8); manca la revisione periodica con responsabile nominato |
| 10 | Governance dei dati | Parziale | Solo `candidate_search_profiles` consensuale, mai CV privati; test di bias pianificati, non ancora eseguiti |
| 11 + All. IV | Documentazione tecnica | Fatto | Questo documento, `docs/architecture.md`, `docs/data-model.md`, OpenAPI generato |
| 12 | Registrazione eventi | Fatto | `audit_log`, `agent_runs`, `agent_steps`, `business_match_runs`; log applicativi redatti |
| 13 | Istruzioni per l'uso | Fatto | Istruzioni per il deployer consegnate con il DPA |
| 14 | Sorveglianza umana | Fatto | Nessuno scarto automatico, shortlist come ordine di lettura, revisione umana nominata dal cliente |
| 15 | Accuratezza e robustezza | Parziale | Scoring riproducibile e test di regressione; manca un piano di test avversariali |
| 19 | Trasparenza verso i candidati | Fatto | Informativa art. 50, pagina pubblica, indirizzo per la spiegazione |
| 26 | Obblighi del deployer | In corso | Supportati con questa pagina, i registri e la formazione |
| 27 | FRIA | In corso | Template per gli enti pubblici, esecuzione con il cliente |
| 43 | Valutazione di conformità | Da avviare | Prima della messa in servizio in UE, entro il 2 dicembre 2027 |

---

## 6. Date

| Data | Cosa |
| --- | --- |
| 2 febbraio 2025 | Divieti (art. 5), già in vigore |
| 2 agosto 2026 | Trasparenza (art. 50), già in vigore |
| **2 dicembre 2027** | Obblighi per i sistemi ad alto rischio standalone dell'Allegato III (Reg. UE 2026/1744) |

---

## 7. GDPR in parallelo

- **DPIA (art. 35)**: obbligatoria — profilazione su larga scala di persone in
  cerca di lavoro.
- **Basi giuridiche**: consenso per la visibilità ai recruiter; esecuzione del
  contratto per l'uso del servizio consumer; interesse legittimo documentato
  dove applicabile.
- **Art. 22**: il punteggio non produce da solo effetti giuridici; la decisione
  è umana. Questo va garantito anche nel processo del cliente, non solo nel
  software.
- **Art. 28**: DPA con ogni azienda, ateneo o agenzia.
- **Art. 27 AI Act**: FRIA per gli enti pubblici (atenei e ITS).
- **Retention**: log sei mesi minimo; profili inattivi archiviati dopo 12 mesi.

---

## 8. Registro dei rischi

| Rischio | Impatto | Mitigazione | Stato |
| --- | --- | --- | --- |
| Bias nei dati dei profili (genere, età, origine) | Discriminazione indiretta | Nessun attributo protetto nelle feature; test di distribuzione dei punteggi per coorte | Pianificato |
| Uso del punteggio come decisione automatica | Violazione art. 14 e art. 22 GDPR | Interfaccia senza azioni di scarto, shortlist come ordine di lettura, contratto che vieta l'automazione | Fatto |
| Pesi obsoleti o non documentati | Perdita di spiegabilità | Pesi e versione salvati in ogni run, breakdown esposto | Fatto |
| Dati personali oltre il necessario | Violazione GDPR | Proiezione pseudonima, contatto solo su consenso | Fatto |
| Prompt injection o input manipolati nei requisiti | Manipolazione della shortlist | I requisiti sono strutturati e modificabili; il punteggio non usa testo libero non validato | Parziale |
| Dipendenza da un fornitore LLM per l'estrazione requisiti | Degrado del servizio | Estrazione deterministica come fallback; il matching non dipende dal LLM | Fatto |

---

## 9. Test di bias e accuratezza

Piano minimo prima della messa in servizio:

1. **Dataset di valutazione**: 500 profili sintetici con distribuzione nota per
   genere, fascia d'età e origine, e requisiti reali di 20 posizioni.
2. **Metriche**: distribuzione dei punteggi per coorte, tasso di ingresso in
   shortlist per coorte, differenza media a parità di competenze.
3. **Soglia di allarme**: scostamento superiore a 5 punti percentuali fra coorti
   a parità di requisiti → revisione dei pesi prima del rilascio.
4. **Regressione**: ogni modifica alla formula gira su un set fisso e produce un
   diff dei punteggi; nessun rilascio senza diff letto.
5. **Cadenza**: a ogni cambio di pesi e almeno una volta l'anno.

Oggi i punti 4 e 5 sono coperti dai test di regressione dello scoring; i punti
1-3 sono da eseguire e questo documento va aggiornato con i risultati.

---

## 10. Incidenti e segnalazioni

- Canale: `ai@example.com` (da sostituire con l'indirizzo reale prima del
  deploy).
- Ogni segnalazione conserva l'identificativo della run e la versione dei pesi.
- Risposta entro 30 giorni con: dati usati, componenti che hanno pesato,
  intervento umano previsto.
- Un output palesemente errato viene riprodotto su un caso sintetico e, se
  sistemico, blocca il rilascio dei pesi successivi.

---

## Cosa manca, in chiaro

1. Nomina formale del responsabile del sistema di gestione del rischio.
2. Esecuzione dei test di bias (§9) con risultati allegati.
3. Piano di test di robustezza su input avversariali.
4. Valutazione di conformità (art. 43) e registrazione nel database UE.
5. Revisione legale del contratto e del DPA con un professionista abilitato:
   questo documento è materiale tecnico, non un parere legale.
