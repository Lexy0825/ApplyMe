# Fonti e scraping — valutazione e decisione

Data della valutazione: 14 novembre 2026. Le licenze vanno ricontrollate prima di
qualsiasi adozione futura.

## Verdetto sui due repository indicati in `ext_tools.txt`

### `joeyism/linkedin_scraper` — **non adottato**

- Il file `LICENSE` è **GPL-3.0**, mentre `pyproject.toml` dichiara
  `license = {text = "Apache 2.0"}`: metadati **in conflitto**. In assenza di
  chiarezza, il caso peggiore (copyleft) si applica.
- Richiede Playwright e una **sessione LinkedIn autenticata** (cookie/session
  file): automatizzare un account utente viola i termini del servizio.
- Manutenzione attiva ma con molte issue aperte; l'API è cambiata in v3.

### `omkarcloud/indeed-scraper` — **non adottato**

- Licenza MIT **sul wrapper**, ma il README espone `GET /jobs/search` su
  `omkar.cloud`: è un client di un'**API ospitata di terzi**, non uno scraper
  locale. Disponibilità gratuita non garantita → non compatibile con il vincolo
  "nessuna API a pagamento".
- Indeed vieta la raccolta automatizzata nei propri termini.

## Decisione

Nessuna delle due dipendenze entra nel progetto. Il backend espone invece
un'interfaccia `BaseSource` con adattatori isolati:

| Fonte | Tipo | Stato | Note |
|---|---|---|---|
| `adzuna` | API JSON documentata, chiave gratuita | **live** | `country=it`: annunci italiani; lo stipendio previsto non è trattato come dichiarato |
| `jooble` | API REST documentata, chiave regionale | **live** | host `it.jooble.org` (una chiave per dominio), 100 richieste/giorno |
| `careerjet` | API partner documentata | **live** | `locale_code=it_IT`, richiede `affid` |
| `jobicy` | API JSON pubblica, senza chiave | **live** | remoto con filtro `geo=italy` |
| `remotive` | API JSON pubblica, senza chiave | **live** | attribuzione e link all'annuncio originale; la keyword viene riverificata localmente |
| `inpa` | REST pubblica di WordPress (`/wp-json/wp/v2/posts`) | **live** | concorsi e selezioni della PA; nessuna chiave, `robots.txt` consente tutto tranne `/wp-admin` |
| `arbeitnow` | API JSON pubblica, senza chiave | disponibile, spenta | portale tedesco: fuori dal default, si riattiva con `SOURCES_ENABLED` |
| `indeed` | fixture locale | **fixture_only**, disabilitata | nessuna rete, `mode="fixture"`, `verified=false` |
| `linkedin` | fixture locale | **fixture_only**, disabilitata | idem, `requires_auth=true` solo per documentare il vincolo |

Le fixture sono in `backend/app/sources/fixtures/*.json`: aziende e annunci
**fittizi**, nessun dato personale, dichiarati come demo in ogni risposta
(`warnings` + `sources[].status`).

## Regole di condotta implementate

- **Nessun bypass**: niente login automatico, CAPTCHA, rotazione proxy o elusione
  di rate limit. Se una fonte lo richiedesse, l'adattatore non esiste.
- **Rate limiting**: token bucket per adattatore (`SOURCE_RATE_LIMIT_PER_MINUTE`,
  default 12/min), con `time.sleep` sul budget. Limite noto: è per processo, non
  distribuito.
- **Retry**: solo su 5xx/timeout, backoff lineare con tetto a 5 s, max 3 tentativi.
- **Isolamento errori**: una fonte che fallisce non blocca le altre;
  `SearchResultSet.sources` riporta `status` ed `error_code` per ciascuna.
- **Contratto**: il tipo viene letto solo dai campi strutturati (`job_type`,
  `job_types`, `employment_type`, `type`); il testo libero non viene usato, per
  non scambiare frasi come “final contract closing” per un contratto. Un tipo
  assente resta visibile come dato sconosciuto.
- **Deduplicazione**: `dedup_key = sha256(normalize(title)|normalize(company)|normalize(location))`
  con `unique` sul database; ogni fetch resta come `job_snapshots`.
- **Disattivazione**: `SOURCES_ENABLED` (env) e toggle per utente in `user_sources`.
- **Trasparenza**: ogni annuncio conserva `url` originale, `source_id` e lo
  snapshot grezzo.

## Fonti senza chiave valutate il 25 novembre 2026

- **inPA — adottato.** `https://www.inpa.gov.it/wp-json/wp/v2/posts` è la REST
  pubblica del portale del reclutamento: nessuna chiave e nessun HTML da
  interpretare. Sono concorsi pubblici, non annunci aziendali, ed è dichiarato
  nell'interfaccia della fonte.
- **Bacheche ATS — scartate.** I feed sono pubblici e senza chiave
  (`boards-api.greenhouse.io`, `{slug}.teamtailor.com/jobs.json`, …), ma senza
  un elenco curato di aziende non producono nulla: la verifica del 25 novembre
  2026 ha trovato 0 annunci italiani sulle bacheche Workable delle aziende
  italiane provate (`cortilia`, `satispay`, `prima`, `yolo`, `hype`,
  `bending-spoons`, `tannico`), `prima.teamtailor.com` è svedese e gli altri
  token provati rispondono 404. Un adaptatore con cinque schemi da mantenere,
  un elenco a carico dell'utente e una geolocalizzazione indovinata dal testo
  ("Rome, NY" passava come Italia) non vale la complessità: la copertura
  italiana arriva dalle fonti con chiave gratuita.
- **Trovolavoro — scartato.** `https://trovolavoro.com/rss` reindirizza a
  `/feed/`, che è il feed del blog aziendale: contiene notizie, non annunci
  (`<item>` assenti alla verifica).
- **Subito Lavoro — non adottato.** Gli annunci sono in `__NEXT_DATA__`
  (`props.pageProps.initialState.items.originalList`, ~30 per pagina), ma la
  pagina è protetta da DataDome: serve impersonazione del browser e proxy
  italiano, cioè manutenzione e aggiramento di una protezione anti-bot.
- **LinkedIn (endpoint "guest") — non adottato.** I dati sono pubblici, ma i
  termini vietano la raccolta automatizzata, il tetto è ~1000 risultati per
  query e il 429 di blocco è indistinguibile da "pochi risultati".
- **InfoJobs Italia — chiuso** il 31 dicembre 2025: nessun lavoro da fare.

## Aggiungere una fonte

Una fonte nuova richiede due cose, non una: l'adattatore in
`backend/app/sources/` e una riga nel catalogo `public.sources`
(`supabase/migrations/0012_source_catalog_italy.sql` è l'esempio). `jobs.source_id`
è una foreign key verso quel catalogo, quindi una fonte assente lì non fa
fallire solo i propri annunci: fa fallire l'intero passo di ricerca con
«jobs references a record that does not exist or is not visible».

## Termini delle fonti attive e attribuzione (verifica del 28 novembre 2026)

Le fonti senza chiave sono quelle effettivamente attive nel default. Le note
seguono quanto dichiarato dalle fonti stesse; vanno riverificate prima di un uso
commerciale su larga scala.

### Jobicy — attribuzione obbligatoria, uso commerciale ammesso

- La API pubblica (`https://jobicy.com/api/jobs`) non richiede chiave né
  approvazione per integrazioni normali, **anche commerciali**.
- I termini chiedono di **creditare Jobicy come fonte originale** e di mantenere
  un **link cliccabile all'annuncio** (`url` restituito); non si possono
  presentare gli annunci come propri né rimuovere l'attribuzione.
- Il feed pubblico copre **gli ultimi 7 giorni**; per i link di candidatura
  diretti serve l'accesso commerciale con chiave, dove l'attribuzione non è
  richiesta.
- Frequenza: una passata automatica non più di una volta all'ora; gestire il
  `429` con un retry differito.
- Riferimenti: <https://jobicy.com/jobs-rss-feed> e
  <https://jobicy.com/api/openapi.json>.
- **Implementazione**: ogni annuncio conserva `url` e `source_id`; la lista
  risultati e il dettaglio mostrano “Fonte: Jobicy” come link all'originale.

### Remotive — link back e nome della fonte

- La API gratuita richiede di **linkare l'annuncio originale e citare
  Remotive**; gli annunci sono **ritardati di 24 ore** rispetto al portale.
- I termini chiedono di **non ripubblicare** i risultati su Google Jobs o
  LinkedIn e indicano un uso molto contenuto (ordine di **4 chiamate al
giorno**); noi restiamo sotto questo limite con il token bucket e la cache per
  ricerca.
- **Uso commerciale**: l'API gratuita è pensata per integrazioni contenute; per
  volumi commerciali Remotive indica una API privata a pagamento. Prima di un
  lancio commerciale va verificato il contratto applicabile.
- Riferimenti: <https://remotive.com/api/remote-jobs> e nota legale della fonte.
- **Implementazione**: link all'originale in lista e nel dettaglio; la keyword
  viene riverificata localmente perché la ricerca della fonte è larga.

### inPA — REST pubblica, licenza da verificare

- `https://www.inpa.gov.it/wp-json/wp/v2/posts` è la REST pubblica del portale
  del reclutamento: nessuna chiave, `robots.txt` consente tutto tranne
  `/wp-admin`.
- Sono **concorsi pubblici**, non annunci aziendali: la UI lo dichiara.
- **Non è stata trovata una licenza di riuso esplicita** per i contenuti: prima
  di un uso commerciale va letta l'informativa del portale e, se serve,
  chiesta autorizzazione. Stato: **[DA VERIFICARE]**.
- **Implementazione**: link all'originale conservato e mostrato; nessun
  contenuto riscritto presentato come nostro.

### Regola comune nella UI

Nessuna fonte `fixture_only` (Indeed, LinkedIn) e nessuna fonte `disabled`
compare nella ricerca dell'utente: l'elenco dei filtri mostra solo le fonti che
hanno davvero girato. Ogni risultato porta il nome della fonte e il link
all'annuncio originale.

## Nota legale

L'uso delle API pubbliche resta soggetto ai termini delle rispettive
piattaforme. Il progetto non dichiara alcuna integrazione "funzionante" con
LinkedIn o Indeed: gli adattatori corrispondenti non eseguono traffico di rete.

## Verifica

```bash
cd backend
uv run python scripts/check_sources.py "python" 5
```

Stampa per ogni fonte `status`, numero di annunci e `error_code`. Senza rete
risponde con `source_unavailable` e non inventa risultati.
