PYTHON ?= python
PLATFORMIO_CORE_DIR ?= $(CURDIR)/.platformio
export PLATFORMIO_CORE_DIR

.PHONY: help setup install run dev-backend dev-frontend simulator-normal simulator-smouldering test coverage lint format typecheck verify frontend-install frontend-dev frontend-build frontend-test frontend-lint frontend-typecheck firmware-build firmware-test docker-up docker-down smoke-test verify-all

help:
	@echo "setup                  Install Python and frontend dependencies"
	@echo "dev-backend            Run the development API"
	@echo "dev-frontend           Run the Vite dashboard"
	@echo "simulator-normal       Run the deterministic normal scenario"
	@echo "simulator-smouldering  Run the deterministic smouldering scenario"
	@echo "verify / verify-all    Verify backend or backend plus frontend"
	@echo "firmware-build/test    Build ESP32 firmware or run native tests"
	@echo "docker-up/down         Start or stop the containerized demo"
	@echo "smoke-test             Test a running local backend and dashboard"

setup: install frontend-install

install:
	$(PYTHON) -m pip install -e '.[dev]'

run:
	$(PYTHON) -m uvicorn evacuation_router.main:app --reload

dev-backend: run

dev-frontend: frontend-dev

simulator-normal:
	$(PYTHON) -m simulator.cli run normal --seed 42

simulator-smouldering:
	$(PYTHON) -m simulator.cli run smouldering --seed 42

test:
	$(PYTHON) -m pytest

coverage:
	$(PYTHON) -m pytest --cov=evacuation_router --cov=simulator --cov-report=term-missing --cov-report=html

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

docker-up:
	docker compose up --build

docker-down:
	docker compose down --remove-orphans

smoke-test:
	$(PYTHON) scripts/smoke_test.py --frontend-url http://127.0.0.1:8080

verify-all: verify
	npm --prefix frontend run format:check
	npm --prefix frontend run lint
	npm --prefix frontend run typecheck
	npm --prefix frontend run test
	npm --prefix frontend run build
