PYTHON ?= python

.PHONY: install run test lint format typecheck verify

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

