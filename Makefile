COMPOSE := docker compose -f infra/docker-compose.yml

.PHONY: up down logs migrate create-user dev-user api-setup web-setup dev-web lint test check

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f api worker

migrate:
	$(COMPOSE) exec api alembic upgrade head

# Interactive: make create-user EMAIL=you@example.com NAME=You
create-user:
	$(COMPOSE) exec api python -m app.cli create-user --email "$(EMAIL)" --name "$(NAME)"

# Local test account; credentials live in api/.env.example.
dev-user:
	grep '^LUMEN_DEV_USER_PASSWORD=' api/.env.example | cut -d= -f2- | \
		$(COMPOSE) exec -T api python -m app.cli create-user \
		--email "$$(grep '^LUMEN_DEV_USER_EMAIL=' api/.env.example | cut -d= -f2-)" \
		--name "Dev" --password-stdin

api-setup:
	cd api && python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'

web-setup:
	cd web && pnpm install

dev-web:
	cd web && pnpm dev

lint:
	cd api && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy app tests
	cd web && pnpm lint && pnpm format:check && pnpm typecheck

# API tests need the dev Postgres (make up); they use a separate lumen_test database.
test:
	cd api && .venv/bin/pytest -q
	cd web && pnpm test

check: lint test
