# syntax=docker/dockerfile:1
# =============================================================================
# TITKUL Public Site API (`public_site_api` serving all 3 websites: main, mamnon, phothong)
# Build context MUST be the repository root (`.`):
#   docker build -f public_site_api/Dockerfile -t titkul-public-site-api .
# =============================================================================

FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PUBLIC_SITE_ROOT="/app" \
    PATH="/opt/venv/bin:$PATH"

RUN apt-get update && apt-get install -y --no-install-recommends \
      curl \
      ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 1001 publicapi \
    && useradd --uid 1001 --gid publicapi --shell /bin/sh --create-home publicapi

WORKDIR /app/public_site_api
COPY public_site_api/requirements.txt ./requirements.txt
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# Copy backend code and shared static `/assets/...` tree verified by `public_image_path()`
COPY --chown=publicapi:publicapi public_site_api/ /app/public_site_api/
COPY --chown=publicapi:publicapi assets/ /app/assets/

RUN mkdir -p /app/upload && chown -R publicapi:publicapi /app/upload

USER publicapi
EXPOSE 8102

HEALTHCHECK --interval=20s --timeout=5s --start-period=10s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8102/api/health || exit 1

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8102"]
