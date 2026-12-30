# syntax=docker/dockerfile:1
# =============================================================================
# TITKUL Main Website (`public_site_react` — Next.js 16 SSR on port 3001)
# Build context MUST be the repository root (`.`):
#   docker build -f public_site_react/Dockerfile -t titkul-public-site-react .
# =============================================================================

FROM node:22-bookworm-slim AS deps
WORKDIR /workspace/public_site_react
COPY public_site_react/package.json public_site_react/package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:22-bookworm-slim AS builder
WORKDIR /workspace/public_site_react

ARG PUBLIC_SITE_URL="https://titkul.vn"
ARG PUBLIC_SITE_API_URL="http://public_site_api:8102"
ARG TITKUL_PRESCHOOL_URL=""
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PUBLIC_SITE_URL=${PUBLIC_SITE_URL} \
    PUBLIC_SITE_API_URL=${PUBLIC_SITE_API_URL} \
    TITKUL_PRESCHOOL_URL=${TITKUL_PRESCHOOL_URL}

COPY --from=deps /workspace/public_site_react/node_modules ./node_modules
COPY assets/ /workspace/assets/
COPY deliverables/ /workspace/deliverables/
COPY public_site_react/ ./

RUN npm run sync-assets && npm run build && npm prune --omit=dev

FROM node:22-bookworm-slim AS runner
WORKDIR /app

ARG PUBLIC_SITE_URL="https://titkul.vn"
ARG PUBLIC_SITE_API_URL="http://public_site_api:8102"
ARG TITKUL_PRESCHOOL_URL=""
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3001 \
    PUBLIC_SITE_URL=${PUBLIC_SITE_URL} \
    PUBLIC_SITE_API_URL=${PUBLIC_SITE_API_URL} \
    TITKUL_PRESCHOOL_URL=${TITKUL_PRESCHOOL_URL}

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 1001 nextjs \
    && useradd --uid 1001 --gid nextjs --shell /bin/sh --create-home nextjs

COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_react/package.json ./package.json
COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_react/next.config.ts ./next.config.ts
COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_react/node_modules ./node_modules
COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_react/public ./public
COPY --from=builder --chown=nextjs:nextjs /workspace/public_site_react/.next ./.next

USER nextjs
EXPOSE 3001

HEALTHCHECK --interval=25s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -fsS http://127.0.0.1:3001/ > /dev/null || exit 1

CMD ["./node_modules/.bin/next", "start", "--hostname", "0.0.0.0", "--port", "3001"]
