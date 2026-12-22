FROM node:22-bookworm-slim
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ARG NEXT_PUBLIC_API_URL
ARG NEXT_PUBLIC_SUPABASE_URL
ARG NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
ARG FRONTEND_ORIGIN
RUN test -n "$NEXT_PUBLIC_API_URL" && test -n "$NEXT_PUBLIC_SUPABASE_URL" && test -n "$NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY" && test -n "$FRONTEND_ORIGIN" && npm run build && chown -R node:node .next
ENV NODE_ENV=production
USER node
CMD ["sh", "-c", "exec node --import ./scripts/load-public-environment.mjs ./node_modules/next/dist/bin/next start --hostname 0.0.0.0 --port ${PORT:-3000}"]
