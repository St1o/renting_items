#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! command -v docker >/dev/null 2>&1; then
    echo "Install and start Docker Desktop or Docker Engine with Compose." >&2
    exit 1
fi
if [ ! -f .env ]; then
    if command -v python3 >/dev/null 2>&1; then python3 scripts/setup.py
    else echo "Copy .env.example to .env and replace its three values.";exit 1;fi
fi
echo "Open http://localhost:8080 when all services are ready."
exec docker compose up --build
