# ─────────────────────────────────────────────────────────────
#  Weather Pipeline – Dockerfile
#  Base: python:3.11-slim (minimal footprint, production-ready)
# ─────────────────────────────────────────────────────────────

FROM python:3.11-slim

# Metadata
LABEL maintainer="Weather Pipeline"
LABEL description="Weather Data Engineering Pipeline for Kottayam, Kerala"
LABEL version="1.0"

# ── System dependencies ───────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpq-dev \
        gcc \
        curl \
    && rm -rf /var/lib/apt/lists/*

# ── Non-root user for security ────────────────────────────────
RUN useradd --create-home --shell /bin/bash pipeline
USER pipeline
WORKDIR /home/pipeline/app

# ── Python dependencies ───────────────────────────────────────
COPY --chown=pipeline:pipeline requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ── Application code ──────────────────────────────────────────
COPY --chown=pipeline:pipeline src/ ./src/
COPY --chown=pipeline:pipeline dashboard/ ./dashboard/
COPY --chown=pipeline:pipeline .env .env

# ── Directory structure ───────────────────────────────────────
RUN mkdir -p data/raw logs

# ── Environment ───────────────────────────────────────────────
ENV PATH="/home/pipeline/.local/bin:$PATH"
ENV PYTHONPATH="/home/pipeline/app/src"
ENV PYTHONUNBUFFERED=1

# ── Expose Streamlit port ─────────────────────────────────────
EXPOSE 8501

# ── Health check ──────────────────────────────────────────────
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

# ── Default command: run one ETL cycle ───────────────────────
CMD ["python", "src/main.py"]
