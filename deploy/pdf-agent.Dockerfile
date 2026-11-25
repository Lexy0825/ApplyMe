# Servizio PDF isolato (lettura CV con provenienza, rendering del CV adattato).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# opencv headless (OCR) richiede libglib e libgomp; senza di loro l'import
# fallisce a runtime e il servizio risponde 500.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libglib2.0-0 libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

COPY PDF_Agent/pyproject.toml ./pyproject.toml
COPY PDF_Agent/app ./app
RUN pip install --no-cache-dir .

EXPOSE 8081

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8081/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8081"]
