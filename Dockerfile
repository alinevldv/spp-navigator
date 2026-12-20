# SPP Navigator as one website: the web app and the API in a single container, for free hosts that
# run one container on one public port (Render, Hugging Face Spaces, Koyeb, ...). See docs/HOSTING.md.
#   docker build -t spp-navigator .
#   docker run --rm -p 3000:3000 spp-navigator        then open http://localhost:3000
# The visitor's browser only talks to the web server; it passes /api/... on to the API inside.
# Fictional data only. The database starts fresh from data/alpenrose each time the container starts.

# 1. Build the web app (Next.js) against the API at /api on the same address.
FROM node:20-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web ./
ENV NEXT_PUBLIC_API_URL=/api NEXT_TELEMETRY_DISABLED=1
RUN npm run build

# 2. The running container: Python for the API, plus Node (copied from step 1) for the web server.
FROM python:3.11-slim-bookworm
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=web /usr/local/bin/node /usr/local/bin/node

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir ".[api,export]"
COPY api ./api
COPY config ./config
COPY data/alpenrose ./data/alpenrose
COPY docs/sources/union-list-critical-medicines-en.xlsx ./docs/sources/
COPY --from=web /web/.next/standalone ./web
COPY --from=web /web/.next/static ./web/.next/static
COPY deploy/start.sh ./start.sh

# Run as an ordinary user (uid 1000, which Hugging Face Spaces expects), never as root.
RUN useradd --create-home --uid 1000 app && mkdir -p /app/var && chown -R app /app/var
USER app

# A public demo: every change needs a demo sign-in, so the roles are enforced (anyone can still
# read). PORT is the public port; most hosts set their own, which wins.
ENV PORT=3000 \
    HOSTNAME=0.0.0.0 \
    NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    SPP_DB_URL=sqlite:////app/var/spp_navigator.sqlite \
    SPP_REQUIRE_SIGN_IN=true \
    SPP_CORS_ORIGINS=""
EXPOSE 3000
CMD ["./start.sh"]
