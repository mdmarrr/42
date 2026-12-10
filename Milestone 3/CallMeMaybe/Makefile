.PHONY: install run debug clean lint lint-strict

export UV_CACHE_DIR ?= $(CURDIR)/.uv-cache
export HF_HOME ?= $(CURDIR)/.hf-cache

install:
	uv sync

run:
	uv run python -m src

debug:
	uv run python -m pdb -m src

clean:
	find . -name "__pycache__" -not -path "./.venv/*" -exec rm -rf {} +
	rm -rf .mypy_cache
	rm -rf data/output

lint:
	uv run flake8 . --exclude=.venv
	uv run mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

lint-strict:
	uv run flake8 .
	uv run mypy . --strict
