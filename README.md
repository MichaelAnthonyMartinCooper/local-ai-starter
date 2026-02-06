# local-ai-starter

Local-first starter kit:
- Postgres (data)
- Qdrant (vector memory)
- Redis (cache/queues)
- Python app (scripts + env)

## Quickstart

1) Start infra
   make up

2) Create .env
   cp .env.example .env

3) Setup Python
   make venv
   make deps

4) Initialize DB schema
   make init-db

5) Run memory demo
   make demo

## Useful
- Stop infra: make down
- View containers: make ps
- Logs: make logs
