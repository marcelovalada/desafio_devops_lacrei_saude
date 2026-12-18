# syntax=docker/dockerfile:1

# ==========================================
# Stage 1: Builder
# ==========================================
FROM python:3.13-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

# Create virtual environment
RUN python -m venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"

# Install dependencies
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt \
    && rm -rf /opt/venv/lib/python*/site-packages/pip* /opt/venv/bin/pip*


# ==========================================
# Stage 2: Production
# ==========================================
FROM python:3.13-slim

# Atualiza pacotes do SO para fechar CVEs da imagem base
# (glibc, openssl, zstd, shadow-utils) e remove pip/ensurepip
# desnecessários em runtime (hardening da imagem de produção).
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/* \
        /usr/local/lib/python*/site-packages/pip* \
        /usr/local/lib/python*/ensurepip \
        /usr/local/bin/pip*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"

# Create non-root user
RUN addgroup --system appuser \
    && adduser --system \
    --ingroup appuser \
    --shell /usr/sbin/nologin \
    appuser

# Copy application files
COPY --chown=appuser:appuser . .

# Configure permissions and application directories
RUN chmod +x /app/entrypoint.sh \
    && mkdir -p /app/data \
    && chown appuser:appuser /app/data

# Run as non-root user
USER appuser

# Application port
EXPOSE 8000

# Container health check
HEALTHCHECK \
    --interval=30s \
    --timeout=5s \
    --start-period=10s \
    --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

# Application entrypoint
ENTRYPOINT ["/app/entrypoint.sh"]
