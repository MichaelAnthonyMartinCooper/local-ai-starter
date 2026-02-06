SHELL := /bin/zsh

up:
	cd infra && docker compose up -d

down:
	cd infra && docker compose down

ps:
	cd infra && docker compose ps

logs:
	cd infra && docker compose logs -f

venv:
	cd app && python -m venv .venv

deps:
	cd app && source .venv/bin/activate && pip install --upgrade pip && pip install -r requirements.txt

init-db:
	cd app && source .venv/bin/activate && python scripts/init_db.py

ingest:
	cd app && source .venv/bin/activate && python scripts/ingest_notes.py

demo:
	cd app && source .venv/bin/activate && python scripts/memory_demo.py

search:
	cd app && source .venv/bin/activate && python scripts/search_notes.py "what did I write about local-first AI?"

reset:
	cd infra && docker compose down -v
	rm -rf app/.venv

bootstrap:
	make up
	test -f .env || cp .env.example .env
	make venv
	make deps
	make init-db
	make ingest


chat:
	cd app && source .venv/bin/activate && python scripts/rag_chat.py "$(Q)"
