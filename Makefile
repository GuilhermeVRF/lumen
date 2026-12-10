COMPOSE := docker compose -f infra/docker-compose.yml

.PHONY: up down logs api-setup web-setup dev-web lint test check

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f api

api-setup:
	cd api && python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'

web-setup:
	cd web && pnpm install

dev-web:
	cd web && pnpm dev

lint:
	cd api && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy app tests
	cd web && pnpm lint && pnpm format:check && pnpm typecheck

test:
	cd api && .venv/bin/pytest -q
	cd web && pnpm test

check: lint test
