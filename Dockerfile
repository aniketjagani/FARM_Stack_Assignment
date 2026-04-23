FROM python:3.11-slim AS base

# Prevent .pyc files and enable unbuffered stdout/stderr for structured logs
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# ── Install dependencies ──────────────────────────────────────────────────────
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Copy application source ───────────────────────────────────────────────────
COPY app/ ./app/

# ── Expose API port ───────────────────────────────────────────────────────────
EXPOSE 8000

# ── Run the server ────────────────────────────────────────────────────────────
# Use 1 worker to keep the asyncio event loop (and in-process worker queue) unified.
# Scale horizontally via multiple containers (each with its own queue) if needed.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
