# WBS-11.2 — Backend container image
# Used for local development (docker compose), CI, staging, and production.

FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install dependencies first so that this layer is cached
# when only the application code changes.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
# Migrations run when the container starts (see CMD).
COPY alembic ./alembic
COPY alembic.ini .

# Run as a non-root user.
RUN useradd --create-home --uid 10001 appuser
USER appuser

# The cloud platform sets PORT; 8000 is the local default.
ENV PORT=8000
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=4)"

# Render's free plan has no pre-deploy command, so the database is migrated on every start.
# A failed migration stops the start: the health check fails and Render keeps the old version.
# Without DATABASE_URL (the CI health check) the migration step is skipped.
# Safe only with a single instance: several instances would migrate at the same time.
CMD ["sh", "-c", "if [ -n \"$DATABASE_URL\" ]; then alembic upgrade head || exit 1; fi; exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
