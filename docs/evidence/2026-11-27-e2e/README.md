# E2E nel browser — 27 novembre 2026

Percorso dei nove passi eseguito nell'interfaccia vera, non via HTTP: Chromium
guidato da Playwright 1.64.1, app Vite su `http://127.0.0.1:5173`, backend su
`127.0.0.1:8000`, PDF Agent su `127.0.0.1:8081`, sink SMTP locale su
`127.0.0.1:1025`. Utente demo: `marco.bellini@applyme.it`.

L'upload passa dal controllo file della pagina: Playwright imposta il PDF con
`setInputFiles()` sull'`input[type=file]` di `/benvenuto`, come farebbe
l'utente. Il file caricato è `cv-browser-e2e.pdf` (94 948 byte), generato con
la foto e un marcatore di run per avere un hash nuovo.

## Mappa screenshot → passo → esito

| Screenshot | Passo | Esito |
| --- | --- | --- |
| `01-accesso.png` | Account | Form di login dell'app; accesso con l'utente demo |
| `02-upload-cv.png` | Upload CV | PDF scelto dal file input, `cv-browser-e2e.pdf` in lettura; 2 esperienze e 11 competenze estratte |
| `03-profilazione.png` | Profilazione | Profilo creato dal CV: headline "Senior Backend Engineer", 2 esperienze, 14 competenze tecniche, 1 formazione |
| `04-filtri.png` | Filtri | Parole chiave `backend`, località "Tutte", 25 annunci trovati |
| `05-annuncio-affinita.png` | Annuncio ≥ 70% | **Senior Data Engineer @ Nebius**, affinità **82%** (4 competenze, 3 parole del titolo, sede Europe/Israel) |
| `06-tailoring.png` | Tailoring | Proposta generata: 10 modifiche, 0 accettate, ognuna con motivo |
| `07-approvazione-cv.png` | Approvazione CV | 10 modifiche accettate su 10, "CV adattato approvato", lettera sbloccata |
| `08-pdf-cv.png` | PDF | Template "Moderno (colore e foto)" e pulsante di download nell'app |
| `08-cv-Marco-Bellini.pdf` | PDF (allegato) | PDF scaricato: 12 132 byte, 2 pagine, header `%PDF-`, 1 XObject immagine in prima pagina |
| `08b-cv-pdf-preview.png` | PDF (anteprima) | Prima pagina renderizzata: accento colore, foto e sezioni del CV |
| `09-lettera.png` | Lettera | Lettera generata (1 313 caratteri) e approvata |
| `10-destinatario.png` | Email destinatario | Destinatario `recruiting@example.com` inserito nel form |
| `11-invio.png` | Invio | "Candidatura inviata"; email reale consegnata al sink |
| `12-applicazioni.png` | Applicazioni | Candidatura tracciata: Senior Data Engineer @ Nebius, stato "Inviata" |

## Email verificata

Il sink ha scritto `.runtime/emails/20261127-204808-5.eml`:

- `From`: `ApplyMe <candidature@applyme.it>`
- `To`: `recruiting@example.com`
- `Subject`: `Candidatura: Senior Data Engineer — Nebius`
- `CV_Marco Bellini.pdf`: 12 132 byte, `%PDF-`, **2 pagine**
- `Lettera_Marco Bellini.pdf`: 2 983 byte, `%PDF-`, **1 pagina**

Gli allegati reali sono copiati in `11-allegati/`; il corpo inizia con
`Dear Hiring Team at Nebius,`.

## Nota sull'esecuzione

La prima generazione del tailoring ha ricevuto un `502` transitorio dal
provider LLM; l'automazione ha riprovato dopo 30 secondi e la generazione è
andata a buon fine. Non è stato riprodotto un difetto applicativo: la richiesta
diretta allo stesso endpoint risponde `200` e la UI espone il pulsante di
nuovo tentativo.

`report.json` contiene i dati macchina del run (passi, punteggio, dimensioni,
allegati e percorso di ogni screenshot). Lo script Playwright vive in
`.runtime/e2e/ui/` (non versionato) perché usa le credenziali del demo user;
le prove versionate sono questa cartella e i suoi artefatti.

## Verifica

Da root del repository:

```bash
(cd backend && .venv/Scripts/python.exe -m pytest tests_local -q)   # 222 passed
(cd backend && .venv/Scripts/python.exe -m ruff check .)            # All checks passed
(cd PDF_Agent && .venv/Scripts/python.exe -m pytest -q)            # 47 passed
(cd frontend && npm run typecheck)                                  # tsc --noEmit
```
