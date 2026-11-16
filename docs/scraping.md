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
| `arbeitnow` | API JSON pubblica, senza chiave | **live** | paginazione limitata a 5 pagine, filtro keyword localmente |
| `remotive` | API JSON pubblica, senza chiave | **live** | attribuzione e link all'annuncio originale; la keyword viene riverificata localmente |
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
