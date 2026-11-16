# Orchestrazione A2A2U

## Macchina a stati

```
created ──► profiling ──► searching ──► ranking ──► awaiting_selection
                                                        │        │
                                          (scelta job)  │        │ (nessuna scelta)
                                                        ▼        ▼
                                                   tailoring   completed
                                                        │
                                                        ▼
                                                awaiting_review
                                                   │        │
                                          (approva)│        │(rifiuta)
                                                   ▼        ▼
                                                 letter   completed
                                                   │
                                                   ▼
                                            awaiting_approval
                                                   │
                                                   ▼
                                               completed

Qualsiasi stato attivo ──► failed | cancelled
failed ──► created (solo con resume esplicito)
```

Le transizioni legali sono in `backend/app/orchestration/machine.py`
(`ALLOWED_TRANSITIONS`); tutto il resto risponde
`409 transition_not_allowed` con la lista degli stati ammessi.

## Piani per tipo di run

| Run | Passi | Stato finale |
|---|---|---|
| `profile` | `profile_extract` | `awaiting_selection` |
| `search` | `job_search` → `salary_estimates` → `ranking` | `awaiting_selection` |
| `ranking` | `ranking` | `awaiting_selection` |
| `tailoring` | `cv_tailoring` | `awaiting_review` |
| `letter` | `cover_letter` | `awaiting_approval` |
| `full` | `profile_extract` → `job_search` → `salary_estimates` → `ranking` | `awaiting_selection` |

I piani sono dati (`PLANS`), non `if`: aggiungere un passo significa aggiungere
una voce e un agente.

## Passo `salary_estimates`

Gira tra la ricerca e il ranking, sugli stessi annunci appena salvati:

- **Payload in ingresso**: `{job_ids, filters}`. I `job_ids` non vengono
decisi dall'agente: il runner legge l'output registrato dello step
`job_search` (`_job_ids_from_run`), così il passo lavora esattamente su ciò che
quella run ha trovato.
- **Output**: `{requested, targets, created, declared, skipped, retired, methods, warnings}`.
`created` sono le righe scritte in `job_estimates`, `declared` gli annunci che
hanno già uno stipendio (nessuna stima), `skipped` quelli senza campione,
`retired` le stime invalidate perché l'annuncio ora dichiara un importo.
- **Nessun I/O di rete, nessun LLM**: il campione sono righe di `jobs` già
presenti (metodo e limiti in [data-model.md](data-model.md#metodo)).
- **Idempotenza**: `cache_key = salary|job:<uuid>|v1`, quindi un rerun aggiorna
le stesse righe. Il passo è anche idempotente a livello di orchestrazione
(`unique (run_id, step_key)`).
- **Errore**: un campione insufficiente non è un errore (finisce in `warnings`);
un errore DB fa fallire lo step e quindi la run, come gli altri passi.

Due passi consecutivi possono puntare allo stesso stato (`job_search` e
`salary_estimates` portano entrambi a `ranking`): in quel caso il runner non
cambia stato ma incrementa comunque `steps_done`, così la timeline resta
coerente (`3/3` nello stato finale di una run `search`).

## Guardie (approvazione umana)

- **Tailoring**: richiede `user_requested=true` **e** un `job_id` scelto.
  Senza, `409 approval_required`.
- **Lettera**: richiede una versione CV in stato `approved`. Il vincolo è
  duplicato nel database (trigger su `cover_letters`) così non può essere
  aggirato da un altro client.
- **Invio solo su richiesta esplicita**: `POST /applications/send` richiede CV
  e lettera già approvati; nessun passo della run contatta la fonte né invia
  email da solo.

## Envelope dei messaggi

```json
{
  "run_id": "uuid",
  "step_key": "job_search",
  "from_agent": "orchestrator",
  "to_agent": "job_search",
  "type": "handoff | result | error | approval_request | approval_decision",
  "payload": {},
  "provenance": [{"source": "listing:arbeitnow", "method": "api", "confidence": 1.0}],
  "confidence": 0.9,
  "attempt": 1,
  "created_at": "2026-11-14T09:00:00Z"
}
```

Ogni handoff e ogni risultato viene persistito in `agent_messages`, quindi la
timeline è ricostruibile: `GET /v1/runs/{id}` restituisce stato, passi, messaggi
e transizioni ammesse.

## Timeout, retry, idempotenza

| Aspetto | Implementazione |
|---|---|
| Timeout per passo | `STEP_TIMEOUT_SECONDS` (default 120), thread con budget; oltre → `step_timeout` |
| Retry | solo errori marcati `transient`, backoff 1.5·attempt, max `STEP_MAX_ATTEMPTS` (3) |
| Idempotenza del passo | `agent_steps` con `unique (run_id, step_key)`; un passo `succeeded` viene riusato |
| Idempotenza della richiesta | header `Idempotency-Key` → `idempotency_keys (user_id, key)` con hash del body; stesso body ⇒ replay della risposta (anche di un errore, così un retry non crea doppioni), body diverso ⇒ `409 idempotency_key_reused`, chiave ancora in corso ⇒ `409 idempotency_in_progress` |
| Quando si applica | `POST /v1/tailorings` e `POST /v1/letters` (tabella `idempotency_keys`); `POST /v1/search`, `POST /v1/runs`, `POST /v1/matches/recompute` usano l'indice unico `agent_runs (user_id, idempotency_key)` e riusano il run già creato |
| Riprovare dopo un errore | `POST /v1/runs/{id}/resume` oppure una **nuova** `Idempotency-Key`: la chiave precedente continua a restituire l'esito registrato |
| Dead-letter | il passo resta `failed` con `error_code`, il run passa a `failed` e `resume` lo riprende con un budget di tentativi fresco |
| Concorrenza worker | `claim_agent_runs` con `FOR UPDATE SKIP LOCKED` + lease `claimed_at` di 10 minuti |

**Limite noto:** un thread Python non è interrompibile. Al timeout il run viene
marcato fallito ma il thread della chiamata upstream può sopravvivere fino alla
chiusura del socket. È documentato qui invece di essere nascosto.

## Osservabilità

- `GET /v1/runs` — ultimi run con stato ed errori.
- `GET /v1/runs/{id}` — stato, passi (tentativi, durata, output), messaggi,
  transizioni ammesse, `is_terminal`.
- `POST /v1/runs/{id}/cancel`, `/resume`, `/decision`.
- `audit_log` — azioni essenziali (avvio, fallimento, cancellazione, decisione)
  senza payload personali.
- Log JSON con redazione per chiave (`cv_text`, `content`, `email`, `token`, …).

## Verifica offline

```bash
cd backend
uv run python scripts/demo_offline_run.py
```

Esegue il motore reale con LLM fake, store in memoria e fonti fixture: verifica
stati, guardie, breakdown del ranking, dead-letter, resume e audit senza database.
