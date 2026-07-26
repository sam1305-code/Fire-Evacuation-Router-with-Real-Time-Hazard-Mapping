PYTHON ?= python
PLATFORMIO_CORE_DIR ?= $(CURDIR)/.platformio
export PLATFORMIO_CORE_DIR

.PHONY: install run test lint format typecheck verify frontend-install frontend-dev frontend-build frontend-test frontend-lint frontend-typecheck firmware-build firmware-test verify-all

install:
	$(PYTHON) -m pip install -e '.[dev]'

run:
	$(PYTHON) -m uvicorn evacuation_router.main:app --reload

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check .

format:
	$(PYTHON) -m ruff format .

typecheck:
	$(PYTHON) -m mypy

verify:
	$(PYTHON) -m ruff format --check .
	$(PYTHON) -m ruff check .
	$(PYTHON) -m mypy
	$(PYTHON) -m pytest

frontend-install:
	npm --prefix frontend install

frontend-dev:
	npm --prefix frontend run dev

frontend-build:
	npm --prefix frontend run build

frontend-test:
	npm --prefix frontend run test

frontend-lint:
	npm --prefix frontend run lint

frontend-typecheck:
	npm --prefix frontend run typecheck

firmware-build:
	platformio run --project-dir firmware

firmware-test:
	platformio test --project-dir firmware -e native

verify-all: verify
	npm --prefix frontend run format:check
	npm --prefix frontend run lint
	npm --prefix frontend run typecheck
	npm --prefix frontend run test
	npm --prefix frontend run build
