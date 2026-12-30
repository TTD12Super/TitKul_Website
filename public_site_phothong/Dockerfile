# syntax=docker/dockerfile:1
# =============================================================================
# TITKUL Phổ thông Website (`public_site_phothong` — Next.js 16 SSR on port 3003)
# Build context MUST be the repository root (`.`):
#   docker build -f public_site_phothong/Dockerfile -t titkul-public-site-phothong .
# =============================================================================

FROM node:22-bookworm-slim AS deps
WORKDIR /workspace/public_site_phothong
COPY public_site_phothong/package.json public_site_phothong/package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:22-bookworm-slim AS builder
WORKDIR /workspace/public_site_phothong

ARG PUBLIC_SITE_URL="http://127.0.0.1:3003"
ARG PUBLIC_SITE_API_URL="http://public_site_api:8102"
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PUBLIC_SITE_URL=${PUBLIC_SITE_URL} \
    PUBLIC_SITE_API_URL=${PUBLIC_SITE_API_URL}

COPY --from=deps /workspace/public_site_phothong/node_modules ./node_modules
COPY assets/ /workspace/assets/
COPY deliverables/ /workspace/deliverables/
COPY public_site_phothong/ ./

RUN npm run sync-assets && npm run build && npm prune --omit=dev

FROM node:22-bookworm-slim AS runner
WORKDIR /app

ARG PUBLIC_SITE_URL="http://127.0.0.1:3003"
ARG PUBLIC_SITE_API_URL="http://public_site_api:8102"
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3003 \
    PUBLIC_SITE_URL=${PUBLIC_SITE_URL} \
    PUBLIC_SITE_API_URL=${PUBLIC_SITE_API_URL}

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 1001 nextjs \
    && useradd --uid 1001 --gid nextjs --shell /bin/sh --create-home nextjs

COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_phothong/package.json ./package.json
COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_phothong/next.config.ts ./next.config.ts
COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_phothong/node_modules ./node_modules
COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_phothong/public ./public
COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_phothong/.next ./.next

USER nextjs
EXPOSE 3003

HEALTHCHECK --interval=25s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -fsS http://127.0.0.1:3003/ > /dev/null || exit 1

CMD ["./node_modules/.bin/next", "start", "--hostname", "0.0.0.0", "--port", "3003"]
