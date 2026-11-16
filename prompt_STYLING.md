# Task 1 — ApplyMe UI, styling e fondazione del progetto

## Ruolo
Sei GPT Luna 6 (free), responsabile di definire e realizzare la UI di ApplyMe e di preparare la base del repository. Lavora nella root del progetto.

## Vincolo di coordinamento: prima il README
Prima di scrivere codice o creare la struttura applicativa, esplora i file presenti, leggi `ext_tools.txt` e scrivi un `README.md` completo abbastanza da orientare gli altri due agenti. Deve includere: obiettivo e flussi del prodotto, architettura proposta, struttura delle cartelle con responsabilità, stack e convenzioni, confini tra frontend/backend/PDF Agent, flussi dei dati, piano di sviluppo e istruzioni per avviare il progetto. Lascia esplicite le decisioni ancora da verificare. Solo dopo aver scritto il README puoi creare cartelle e codice. Gli altri agenti leggeranno quel README prima di iniziare le rispettive task.

## Prodotto
ApplyMe è una web app per utenti (A2U) che orchestrano uno o più agenti AI per:
1. Importare un CV e link facoltativi (portfolio, LinkedIn), analizzarli e costruire un profilo professionale riutilizzabile.
2. Cercare annunci da fonti selezionabili (Indeed, LinkedIn e fonti simili), usando keyword e filtri facoltativi, e salvare quelli pertinenti.
3. Per un annuncio scelto dall’utente, adattare contenuti e ordine delle skill del CV; supportare formati diversi, in particolare PDF.
4. Dopo la revisione/approvazione del CV, generare una lettera di presentazione mirata.

L’utente deve poter rivedere e approvare i contenuti prima di considerarli definitivi o usarli per un’application.

## UI e stile
Ispeziona l’intero progetto per individuare UI o asset esistenti. Al momento la root potrebbe non contenere un’interfaccia: se non ne trovi, non inventare uno stile preesistente. Definisci una direzione visiva coerente per ApplyMe e documentala nel README. Crea una web app curata, responsive e accessibile, con gerarchia chiara, stati vuoti/caricamento/errore, navigazione semplice e componenti riutilizzabili. Il prodotto deve sembrare uno strumento professionale per la ricerca di lavoro, non una dashboard generica. Non bloccare la realizzazione aspettando un backend funzionante: usa dati demo chiaramente identificati e contratti/mock facilmente sostituibili.

Prevedi almeno le viste essenziali: onboarding/profilo, CV e importazione, ricerca e risultati, dettaglio annuncio salvato, workflow di tailoring del CV con confronto/revisione, lettera di presentazione, cronologia applications e impostazioni fonti/filtri. Rappresenta chiaramente stipendio o altri dati eventualmente forniti dalla cache, con badge e spiegazione “dato stimato dalla cache”, separandoli dai dati verificati della fonte.

## Fondazione e versioning
- Scegli stack frontend compatibile con la struttura realmente disponibile; documenta la scelta.
- Crea struttura iniziale completa ma non duplicare responsabilità che spettano al backend Python o a `/PDF_Agent`.
- Aggiungi file di configurazione e placeholder mancanti necessari per una base avviabile, con attenzione a non committare segreti.
- Mantieni `ext_tools.txt`: include `https://github.com/joeyism/linkedin_scraper` e `https://github.com/omkarcloud/indeed-scraper`; trattali come piste da valutare, non come dipendenze automaticamente sicure o funzionanti. Aggiungi eventuali strumenti analoghi solo dopo averne verificato licenza, manutenzione, termini della fonte e compatibilità.
- Assicurati che il `.gitignore` escluda `.env`, credenziali, cache e artefatti generati.
- Crea commit Git solo se è possibile farlo senza includere segreti e senza alterare commit preesistenti; non riscrivere la storia.

## Consegna
Implementa la UI e la base frontend, aggiorna README con la struttura effettivamente creata e le istruzioni reali. Elenca file creati, scelte progettuali, comandi d’avvio e ciò che resta ai due agenti. Non dichiarare completate integrazioni backend/PDF che sono solo mock.
