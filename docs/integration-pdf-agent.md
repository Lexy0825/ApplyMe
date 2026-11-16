# Integrazione PDF Agent

Il sottosistema PDF è un servizio separato. Il backend **non** importa librerie
PDF e **non** genera documenti: sposta byte verso un URL e riceve byte o JSON.

## Contratto usato dal backend

Implementato in `backend/app/pdf_agent.py` (modulo del task PDF). Il backend lo
importa come confine di integrazione e non lo duplica.

```text
GET  {PDF_AGENT_URL}/health
  -> {"status": "ok", "version": "0.1.0", "ocr": true}

POST {PDF_AGENT_URL}/v1/extract      multipart/form-data
  file=<pdf>, language=<opzionale>
  -> {"document": {...}, "provenance": [...], "warnings": [...],
      "pages": 2, "ocr_used": false}

POST {PDF_AGENT_URL}/v1/photo        multipart/form-data
  file=<pdf>
  -> {"photo": "data:image/jpeg;base64,..."} oppure {"photo": null}

POST {PDF_AGENT_URL}/v1/render       application/json
  {"content": {...}, "template": "classic"}
  -> PDF bytes (validati con magic bytes %PDF-)
```

Header: `Authorization: Bearer $PDF_AGENT_TOKEN` (se impostato),
`X-Request-Id` per la correlazione. Timeout `PDF_AGENT_TIMEOUT_SECONDS`
(default 60), fino a 3 tentativi sui soli errori transitori.

## Come lo usa il backend

| Endpoint | Chiamata | Esito |
|---|---|---|
| `POST /v1/cv/documents/{id}/parse` | scarica il PDF da Storage → `extract` | nuova `cv_version` in stato `draft` con `provenance` (pagine, OCR, warning) |
| `GET /v1/cv/versions/{id}/photo` | se manca `basics.photo`, scarica l'originale → `photo` | data URL JPEG o `null`; la foto è opzionale |
| `POST /v1/letters/{id}/render` | `render({kind:"cover_letter", text, job_id})` | `application/pdf` |

Il file originale non viene mai sovrascritto: ogni output è una nuova versione.

## Errori mappati

| Errore | HTTP | Codice |
|---|---|---|
| `PdfAgentNotConfigured` | 503 | `pdf_agent_not_configured` |
| `PdfAgentUnavailable` | 502 | `pdf_agent_unavailable` |
| `PdfAgentRejected` | 422 | `validation_error` (con `details.service = "pdf_agent"`) |

**Nessun successo finto**: se `PDF_AGENT_URL` non è impostata, l'endpoint
fallisce con 503. Non esiste un percorso che restituisca un PDF generato
localmente o un contenuto inventato.

## Configurazione

```env
PDF_AGENT_URL=http://127.0.0.1:8081
PDF_AGENT_TOKEN=
PDF_AGENT_TIMEOUT_SECONDS=60
```

Il token, se previsto dal servizio, resta solo nelle variabili d'ambiente del
backend: il browser non vede mai questo URL.

## Dati e privacy

- Il servizio PDF non riceve credenziali Supabase né sessioni utente.
- Il backend non logga né i byte del file né il testo estratto: solo `bytes`,
  `pages`, `ocr_used`, `warnings`, `duration_ms`.
- Il percorso Storage è `{user_id}/{document_id}/{filename}` e il backend lo
  valida prima di firmare un URL di download.

## Stato dell'integrazione

- Client e mapping errori: implementati e verificati staticamente (import e
  generazione OpenAPI).
- Endpoint `parse` e `render`: **non verificati** contro un'istanza reale del
  servizio. Servono `PDF_AGENT_URL` attivo e un PDF di prova.
- La forma di `document` dipende dal PDF Agent: quando il servizio sarà
  disponibile, allineare `frontend/src/types` (`CvContent`) e, se necessario,
  aggiungere una normalizzazione in `backend/app/api/routes_cv.py`.
