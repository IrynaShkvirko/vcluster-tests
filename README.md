# vcluster-tests

UI + API test framework for [vCluster Platform](https://www.vcluster.com/), built with
Python, pytest and Playwright.

## Quick start

```bash
make setup             # install pinned dependencies + git hooks (needs uv)
cp .env.example .env   # then set ADMIN_PASSWORD
make lint              # ruff + mypy
make test              # run the suite
```

## Layout

```
framework/      reusable code: config, API client, page objects, plugins
tests/unit/     self-tests of the framework (no Platform needed)
conftest.py     shared fixtures
```

## Test markers

| Marker  | Meaning |
|---------|---------|
| `unit`  | framework self-tests, no Platform needed |
| `smoke` | fast critical-path checks, run on every PR |
| `api`   | REST API only |
| `ui`    | drives the browser |
| `e2e`   | mixes API and UI |
| `slow`  | takes over ~30s (e.g. creates a real vcluster) |

Run a subset: `uv run pytest -m "smoke and not slow"`.

## Roadmap

1. Skeleton and tooling ← *this*
2. API client, auth and logging
3. Allure reporting
4. Projects API, data factories and cleanup
5. UI foundation (page objects, login state)
6. Virtual clusters and end-to-end lifecycle test
7. API coverage report
8. Parallel runs, random order, retries
9. CI (GitHub Actions)
