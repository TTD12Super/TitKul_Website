# syntax=docker/dockerfile:1
# =============================================================================
# TITKUL Sota Admin Backend (`sota_api` + compiled `sota_admin` SPA + `social_worker`)
# Build context MUST be the repository root (`.`):
#   docker build -f sota_api/Dockerfile -t titkul-sota-api .
# =============================================================================

# Stage 1 — Compile `sota_admin` React 19 + Vite SPA into `/workspace/sota`
FROM node:22-bookworm-slim AS admin-builder
WORKDIR /workspace/sota_admin
COPY sota_admin/package.json sota_admin/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY sota_admin/ ./
RUN npm run build

# Stage 2 — Python FastAPI + ffmpeg runtime (serves both `sota_api` and `social_worker`)
FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN apt-get update && apt-get install -y --no-install-recommends \
      curl \
      ffmpeg \
      ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 1001 sota \
    && useradd --uid 1001 --gid sota --shell /bin/sh --create-home sota

WORKDIR /app/sota_api
COPY sota_api/requirements.txt ./requirements.txt
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# Keep `/app` as ROOT (`Path(__file__).resolve().parents[1]`):
#   /app/sota_api  -> FastAPI app & worker modules
#   /app/sota      -> Compiled React Admin SPA served at `/sota/`
#   /app/upload    -> Shared media volume
#   /app/caches    -> Thumbnail cache volume
COPY --chown=sota:sota sota_api/ /app/sota_api/
COPY --from=admin-builder --chown=sota:sota /workspace/sota/ /app/sota/

RUN mkdir -p /app/upload /app/caches /app/sota_api/.runtime \
    && chown -R sota:sota /app/upload /app/caches /app/sota_api/.runtime

USER sota
EXPOSE 8101

HEALTHCHECK --interval=20s --timeout=5s --start-period=15s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8101/api/health || exit 1

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8101"]
