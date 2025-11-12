.PHONY: setup crawl silver gold lint test format

PYTHON ?= python
HOTSTORE ?= hotstore
DATE ?= $(shell date -u +%Y-%m-%d)
START ?= $(DATE)
END ?= $(DATE)

setup:
	$(PYTHON) -m pip install -e .[dev]

crawl:
	$(HOTSTORE) crawl --config-dir config --sources all

silver:
	$(HOTSTORE) to-silver --config-dir config --date $(DATE)

gold:
	$(HOTSTORE) to-gold --config-dir config --date-range $(START):$(END)

lint:
	ruff check src tests
	black --check src tests
	mypy src

test:
	pytest

format:
	black src tests
	ruff check --fix src tests
