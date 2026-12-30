# syntax=docker/dockerfile:1
# =============================================================================
# TITKUL Mầm non Website (`public_site_mamnon` — Next.js 16 SSR on port 3002)
# Build context MUST be the repository root (`.`):
#   docker build -f public_site_mamnon/Dockerfile -t titkul-public-site-mamnon .
# =============================================================================

FROM node:22-bookworm-slim AS deps
WORKDIR /workspace/public_site_mamnon
COPY public_site_mamnon/package.json public_site_mamnon/package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:22-bookworm-slim AS builder
WORKDIR /workspace/public_site_mamnon

ARG PUBLIC_SITE_URL="https://mamnon.titkul.vn"
ARG PUBLIC_SITE_API_URL="http://public_site_api:8102"
ARG NEXT_PUBLIC_TITKUL_MAIN_URL="https://titkul.vn"
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PUBLIC_SITE_URL=${PUBLIC_SITE_URL} \
    PUBLIC_SITE_API_URL=${PUBLIC_SITE_API_URL} \
    NEXT_PUBLIC_TITKUL_MAIN_URL=${NEXT_PUBLIC_TITKUL_MAIN_URL}

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=deps /workspace/public_site_mamnon/node_modules ./node_modules
COPY assets/ /workspace/assets/
COPY deliverables/ /workspace/deliverables/
COPY public_site_mamnon/ ./

RUN npm run build && npm prune --omit=dev

FROM node:22-bookworm-slim AS runner
WORKDIR /app

ARG PUBLIC_SITE_URL="https://mamnon.titkul.vn"
ARG PUBLIC_SITE_API_URL="http://public_site_api:8102"
ARG NEXT_PUBLIC_TITKUL_MAIN_URL="https://titkul.vn"
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3002 \
    PUBLIC_SITE_URL=${PUBLIC_SITE_URL} \
    PUBLIC_SITE_API_URL=${PUBLIC_SITE_API_URL} \
    NEXT_PUBLIC_TITKUL_MAIN_URL=${NEXT_PUBLIC_TITKUL_MAIN_URL}

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 1001 nextjs \
    && useradd --uid 1001 --gid nextjs --shell /bin/sh --create-home nextjs

COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_mamnon/package.json ./package.json
COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_mamnon/next.config.ts ./next.config.ts
COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_mamnon/node_modules ./node_modules
COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_mamnon/public ./public
COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_mamnon/.next ./.next

USER nextjs
EXPOSE 3002

HEALTHCHECK --interval=25s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -fsS http://127.0.0.1:3002/ > /dev/null || exit 1

CMD ["./node_modules/.bin/next", "start", "--hostname", "0.0.0.0", "--port", "3002"]
