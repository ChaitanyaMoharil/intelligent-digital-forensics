#!/usr/bin/env bash
# One-shot local setup for IDF (Docker Desktop required).

set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Created .env from .env.example — edit secrets before production use."
fi

docker compose up --build -d
echo "Waiting for backend..."
sleep 8
docker exec idf_backend python3 /app/fix_password.py || true
echo "IDF stack is up. API docs: http://localhost:8000/docs"
