#!/usr/bin/env bash
# Starts the API (inside the container only) and the web server (public). Used by the Dockerfile.
# If either stops, the container stops too, so the host restarts it instead of serving half a site.
set -euo pipefail

# The address suppliers' confirmation links point to. Render tells the container its own address;
# on other hosts set SPP_PUBLIC_URL to the site's address.
export SPP_PUBLIC_URL="${SPP_PUBLIC_URL:-${RENDER_EXTERNAL_URL:-http://localhost:${PORT}}}"

trap 'kill 0' TERM INT  # pass the host's stop signal on to both servers

python -m uvicorn api.main:create_app --factory --host 127.0.0.1 --port 8001 &
node web/server.js &

wait -n  # returns as soon as one of the two stops
exit 1
