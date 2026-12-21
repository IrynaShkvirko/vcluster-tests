# vcluster-tests

UI + API test framework for [vCluster Platform](https://www.vcluster.com/), built with
Python, pytest and Playwright.

## Quick start

```bash
make setup             # install pinned dependencies + git hooks (needs uv)
cp .env.example .env   # then set ADMIN_PASSWORD
make lint              # ruff + mypy
make test              # run the suite (needs a running Platform)
make test-unit         # framework self-tests only, no Platform needed
make smoke             # critical-path checks
```

## Reporting (Allure)

Every run writes results to `allure-results/`. `make report` builds the HTML report and opens it
(needs the [Allure CLI](https://allurereport.org/docs/install/), e.g. `brew install allure`).

- Each API call is a step (`METHOD path`) with the request and response attached, secrets masked.
- Captured logs are attached to each test.
- The *Environment* panel shows the Platform version and URL; pytest markers appear as tags,
  and tests are grouped by feature.

## Logging

Every API call is logged as `METHOD path -> status (ms)`. Logs appear in the output of failing
tests. Add `--log-level=DEBUG` to include request and response bodies, and `-o log_cli=true` to
stream logs live. Passwords, access keys and tokens are masked (`framework/redact.py`) and
headers are never logged.

## Layout

```
framework/      reusable code: config, API client, page objects, plugins
  api/          HTTP client (Playwright APIRequestContext) and endpoint helpers
tests/api/      REST API tests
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

1. Skeleton and tooling
2. API client, auth and logging
3. Allure reporting ← *this*
4. Projects API, data factories and cleanup
5. UI foundation (page objects, login state)
6. Virtual clusters and end-to-end lifecycle test
7. API coverage report
8. Parallel runs, random order, retries
9. CI (GitHub Actions)
