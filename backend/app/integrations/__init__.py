"""External integration boundaries.

* **PDF Agent** — implemented in :mod:`app.pdf_agent` (owned by the PDF task):
  ``GET /health``, ``POST /v1/extract``, ``POST /v1/render``. The backend never
  parses a document in-process and never fabricates a rendering when the service
  is not configured: it fails with ``pdf_agent_not_configured``.
* **Supabase Storage** — helpers in :mod:`app.integrations.storage`. Files are
  private, addressed by ``{user_id}/{document_id}/{filename}`` and only ever
  reached through short-lived signed URLs.
* **LLM providers** — :mod:`app.llm` (Groq, Gemini placeholder, fake).
* **Job sources** — :mod:`app.sources` (isolated adapters).
"""
