.PHONY: setup test lint api web worker
setup:
	uv sync --frozen
	cd apps/web && npm ci
test:
	uv run pytest -q
lint:
	uv run ruff check apps/api tests
	uv run ruff format --check apps/api tests
	uv run mypy apps/api
	cd apps/web && npm run lint
api:
	PYTHONPATH=apps/api uv run uvicorn jarvis.api:app --host 127.0.0.1 --port 8000
web:
	cd apps/web && npm run dev
worker:
	PYTHONPATH=apps/api uv run python -m jarvis.worker
