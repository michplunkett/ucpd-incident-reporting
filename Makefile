.DEFAULT_GOAL := lint

.PHONY: install
install:
	uv sync

.PHONY: lint
lint: create-requirements
	pre-commit run --all-files

.PHONY: create-requirements
create-requirements:
	uv export --no-dev --no-emit-project --output-file requirements.txt --quiet

.PHONY: test
test:
	pytest -vs tests/ --cov --cov-report=term-missing

.PHONY: run
run:
	gunicorn incident_reporting.main:app --worker-class uvicorn.workers.UvicornWorker --reload

.PHONY: deploy
deploy:
	gcloud app deploy app.yaml
