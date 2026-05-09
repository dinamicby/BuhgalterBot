.PHONY: install lint test test-fast format migrate up down logs

install:
	pip install -e ".[dev]"

lint:
	ruff check .
	mypy buhgalterbot

format:
	black .
	ruff check --fix .

test:
	pytest -v

test-fast:
	pytest -v -m "not slow"

migrate:
	alembic upgrade head

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f bot worker
