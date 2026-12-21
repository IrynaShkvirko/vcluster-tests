.PHONY: setup lint fmt test test-parallel test-ci test-fast test-unit smoke report clean refresh-spec

# Extra pytest arguments, e.g. make test-ci ARGS='-m "not needs_activation"'
ARGS ?=

# Parallel workers. The Platform and its host cluster are shared, so keep this modest.
WORKERS ?= 4

setup:
	uv sync
	uv run playwright install chromium
	uv run pre-commit install

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy

fmt:
	uv run ruff check --fix .
	uv run ruff format .

test:
	uv run pytest

test-parallel:
	uv run pytest -n $(WORKERS)

# CI: parallel, and one retry per failed test (retried tests are tagged "retried" in Allure).
test-ci:
	uv run pytest -n $(WORKERS) --reruns 1 --reruns-delay 2 $(ARGS)

# Everything except tests that create real vclusters (~1 min each).
test-fast:
	uv run pytest -m "not slow"

test-unit:
	uv run pytest -m unit

smoke:
	uv run pytest -m smoke

# Build the HTML report from the last run and open it in the browser.
report:
	allure generate allure-results -o allure-report --clean
	allure open allure-report

# Delete every project the tests created (labelled managed-by=vcluster-tests).
clean:
	uv run python -m framework.cleanup

# Re-snapshot the API operations from the running Platform (after a Platform upgrade).
refresh-spec:
	uv run python -m framework.coverage.spec
