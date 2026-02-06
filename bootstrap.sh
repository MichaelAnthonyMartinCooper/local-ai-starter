#!/usr/bin/env bash
set -euo pipefail

echo "==> Starting infra..."
make up

echo "==> Creating .env if missing..."
if [ ! -f .env ]; then
  cp .env.example .env
fi

echo "==> Creating venv + installing deps..."
make venv
make deps

echo "==> Initializing database schema..."
make init-db

echo "==> Ingesting notes..."
make ingest

echo "==> Done. Try:"
echo "    make search"
