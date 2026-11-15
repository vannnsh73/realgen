.PHONY: dev api worker web test lint seed eval

dev:
	python scripts/dev.py

api:
	cd apps/api && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

worker:
	cd apps/api && python -m celery -A app.workers.celery_app.celery_app worker --loglevel=info

web:
	npm --prefix apps/web run dev

test:
	cd apps/api && python -m pytest

lint:
	cd apps/api && ruff check app tests
	cd apps/api && mypy app
	cd apps/web && npm run lint

seed:
	cd apps/api && python seed.py

eval:
	cd apps/api && python -m app.eval
