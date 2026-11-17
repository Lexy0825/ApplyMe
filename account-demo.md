# Account demo di ApplyMe

Credenziali pronte per provare l'applicazione. Valgono solo sul progetto
Supabase di **sviluppo**: non sono credenziali di produzione e vanno ruotate o
eliminate prima di aprire il sito a utenti reali (vedi `SECURITY.md`).

| Account | Password | Ruolo | Cosa mostra |
| --- | --- | --- | --- |
| `candidato@applyme.it` | `ApplyMe-Candidato-2026!` | Candidato con dati | Profilo compilato (product designer, Milano, 7 anni di esperienza) e 3 candidature già in archivio con cronologia |
| `nuovo@applyme.it` | `ApplyMe-Nuovo-2026!` | Candidato appena creato | Stato vuoto: onboarding, tutorial del primo accesso, profilo da compilare |
| `azienda@applyme.it` | `ApplyMe-Azienda-2026!` | Azienda | Accesso al portale aziende (porta 5174) |
| `admin@applyme.it` | `ApplyMe-Admin-2026!` | Amministratore | Endpoint amministrativi e diagnostica delle dipendenze |

## Candidature già presenti nell'account candidato

| Annuncio | Azienda | Stato | Ultima attività |
| --- | --- | --- | --- |
| Senior Product Manager (w/m/d) | Lanesplanes | `interviewing` | Colloquio tecnico confermato |
| Senior Data Analyst (f/m/x) | sparetech | `submitted_manually` | Lettera e CV inviati al recruiter |
| Sales Development Representative | Livekit | `draft` | Candidatura creata, da rivedere |

Aprendo **Applicazioni** con `candidato@applyme.it` si vedono le tre card con
stato, prossima azione e cronologia eventi; i link portano all'annuncio, al
tailoring del CV e alla lettera. L'account `nuovo@applyme.it` serve invece a
mostrare l'esperienza di primo accesso (tutorial e stati vuoti) senza dati
preesistenti.

## Dove si usano

| Servizio | Indirizzo |
| --- | --- |
| App candidati | http://127.0.0.1:5173 |
| Portale aziende | http://127.0.0.1:5174 |
| API candidati | http://127.0.0.1:8000 |
| API business | http://127.0.0.1:8001 |

Servono il `.env` nella radice del progetto (Supabase, chiavi, CORS) e
`frontend/.env.local` con `VITE_SUPABASE_URL` e `VITE_SUPABASE_ANON_KEY`.
Avvio: `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000` in `backend/`
e `npm run dev` in `frontend/`.

## Limiti noti durante la demo

- **Invio email non configurato**: senza SMTP il pulsante di invio candidatura
  non recapita nulla. Le candidature già in archivio sono dati demo e si
  possono consultare normalmente.
- **Portale aziende**: lo schema business non è applicato a questo progetto
  Supabase, quindi le pagine che leggono i dati aziendali rispondono
  `503 business_schema_missing`.
- **Rate limit**: invio candidature 5/60 s, ricerca 20/60 s, azioni LLM 10/60 s,
  login 10 tentativi/15 min per email. Cliccando velocemente si può ricevere
  `429` con `Retry-After`: è il comportamento atteso.
- **GitHub Pages**: il branch `gh-pages` contiene il build statico, ma il sito
  non è attivo (Pages non abilitato sul repository). Anche attivandolo,
  l'interfaccia avrebbe bisogno di un'API pubblica raggiungibile: senza
  `VITE_API_BASE_URL` le chiamate finirebbero su `lexy0825.github.io` e
  risponderebbero `404`.
- I dati (annunci, candidature, profilo) sono fittizi e non contengono
  informazioni personali reali.
