# vcluster-tests

UI + API test framework for [vCluster Platform](https://www.vcluster.com/), built with
Python, pytest and Playwright.

## Quick start

```bash
make setup             # install pinned dependencies, Chromium, git hooks (needs uv)
cp .env.example .env   # then set ADMIN_PASSWORD
make lint              # ruff + mypy
make test              # run the suite (needs a running Platform)
make test-unit         # framework self-tests only, no Platform needed
make smoke             # critical-path checks
make test-fast         # everything except tests that create real vclusters (~1 min each)
make test-parallel     # 4 workers (WORKERS=n to change), random order
make test-ci           # parallel + one retry per failed test
make clean             # delete all test-created data from the Platform
make refresh-spec      # re-snapshot the API operations (after a Platform upgrade)
make docker-test       # the suite in Docker: no local Python or browsers needed
```

## Architecture

```mermaid
flowchart TB
    subgraph tests["tests/: what is checked (no selectors, no URLs)"]
        unit["unit/<br/>framework self-tests"]
        api["api/"]
        ui["ui/"]
        e2e["e2e/<br/>arrange via API, act in UI"]
    end

    subgraph fixtures["fixtures: conftest.py, tests/conftest.py"]
        clients["api, anon_api, new_client"]
        data["project_factory, vcluster_factory<br/>(create + automatic cleanup)"]
        browser["page (logged in), anon_page"]
    end

    subgraph framework["vct/: how"]
        pages["ui/pages<br/>page objects, role locators"]
        resources["api: ResourceApi → Projects, VClusters,<br/>Users, Teams, VClusterTemplates"]
        client["api/client: ApiClient<br/>logging, secret masking, Allure steps,<br/>schema checks"]
        support["factories · waits · cleanup · config"]
        coverage["coverage<br/>recorder + report plugin"]
    end

    platform[("vCluster Platform<br/>REST API + web UI")]

    tests --> fixtures
    fixtures --> framework
    pages --> platform
    resources --> client --> platform
    client -. records calls .-> coverage
```

Adding a resource means adding a model, a `ResourceApi` subclass, a payload factory and a factory
fixture. Adding a screen means adding a page object. Nothing else changes.

For a walkthrough of the framework and what it found in the product, see
[docs/demo.md](docs/demo.md).

## UI tests

- **Page objects** (`vct/ui/pages/`) locate elements by role and accessible name, the way a
  user or screen reader finds them. The Platform UI is closed source and has almost no `data-testid`s.
- **Login once per session**: `ui_storage_state` logs in through the UI and saves the browser
  state; `page` starts already logged in. Tests that log out use `anon_page` and log in themselves,
  because logout revokes the access key on the server.
- Requests to **third-party hosts are blocked** (the UI loads analytics and widgets).
- **On failure**: a screenshot is attached to the Allure report; the Playwright trace is kept in
  `test-results/` and the report shows the command to open it. Traces are not attached because they
  record typed passwords and tokens.
- Known product defects are `xfail(strict=True)`: the test starts failing when the defect is fixed.
  Current ones: login `<label>`s not associated with inputs; vcluster name > 48 chars returns 500
  instead of 422; a project's unset lists are `null` instead of arrays (see "Response schemas").

Watch a run: `uv run pytest -m ui --headed --slowmo 300`.

## Parallel runs, random order, retries

- **pytest-xdist**: `make test-parallel` (`-n 4`). Tests are parallel-safe because every test creates
  its own uniquely named data; each worker logs in and keeps its own browser state.
- Tests marked `slow` (they create real vclusters) are put in one xdist group, so they run one at a
  time on a single worker instead of starting many control planes at once on the shared host cluster.
  That costs wall time (~90s instead of ~60s on 4 workers); drop the group in `conftest.py` if the
  host has room.
- **pytest-randomly** shuffles test order on every run, to catch hidden dependencies between tests.
  The seed is printed at the top; repeat an order with `--randomly-seed=<seed>`, or turn
  it off with `-p no:randomly`.
- One **run id** (label `test-run`) is shared by all workers of a run.
- **Retries** (`--reruns 1`) are for CI only (`make test-ci`), never locally. A retried test is
  tagged `retried` in Allure, and its failed attempt is kept under *Retries*: a retry should never
  hide a flaky test.

## CI (GitHub Actions)

`.github/workflows/tests.yml` runs on every pull request, on pushes to `main`, and on demand:

1. **lint-and-unit**: ruff, mypy, unit tests.
2. **platform**: creates a kind cluster, installs a fresh vCluster Platform with
   `scripts/ci/start-platform.sh` (also usable locally against any throwaway cluster), runs
   `make test-ci` (parallel, one retry), and publishes the API coverage in the job summary. The Allure
   HTML report, API coverage and Playwright traces are uploaded as the `test-reports` artifact.

The admin password is generated per job (the Platform is destroyed with it), so no repository
secrets are needed.

**Activation limit.** A fresh Platform must be activated with a one-time code sent by email before
it allows vclusters, teams or the logged-in UI, which a CI job can't receive. Tests that need an
activated Platform are marked `needs_activation` and skipped in CI; run the full suite locally
against an activated instance (`make test-parallel`). Everything else (auth, projects, users,
templates, login page, coverage) runs in CI.

## Running in Docker

Needs only Docker (OrbStack, Docker Desktop or Docker Engine) and a filled-in `.env`:

```bash
make docker-test                              # build the image, run the suite with 4 workers
make docker-test ARGS='-m smoke'              # any pytest arguments
make docker-test WORKERS=2 ARGS='tests/api'
```

- The image (`Dockerfile`) is Microsoft's Playwright Python image, pinned to the Playwright version in
  `uv.lock` so its Chromium matches, plus the locked dependencies (no dev tools).
- **The repo is mounted** into the container: edited tests run without a rebuild (rebuild after
  changing dependencies), and reports land in `allure-results/`, `test-results/` and
  `api-coverage/` as usual, owned by your user. `make report` works afterwards.
- **Settings**: `.env` is read through the mount and is never copied into the image
  (`.dockerignore`). `BASE_URL`, `ADMIN_*`, `VERIFY_TLS` and `PLATFORM_VERSION` exported in the
  shell override it.
- **Network**: the container uses the host network, so `https://localhost:9898` reaches the
  port-forwarded Platform. If your Docker doesn't support host networking, run the image yourself
  with `BASE_URL=https://host.docker.internal:9898` (port-forward with `--address 0.0.0.0` on Linux).
- Without the mount the image still runs on its own copy of the tests:
  `docker run --rm --network host --env-file .env vcluster-tests -m smoke`.

## Test data

- **Factories** (`vct/utils/factories.py`) build valid payloads with unique names; tests override
  only what they care about: `project_factory(display_name="Team A")`.
- **Factory fixtures** (`project_factory`, `project`, `vcluster_factory`, `user_factory`,
  `team_factory`, `template_factory`) create through the API and delete everything they created
  after the test, pass or fail. The name is recorded before the create request, so an object the
  server created is cleaned up even if the client then raised (e.g. on a schema mismatch).
- **Permissions**: `restricted_api` is a client logged in as a fresh user with no extra rights
  (`user_factory` sets a random password). Permission tests only attempt writes on objects the tests
  created, so a broken permission check can't damage real data.
- **New resource = model + `ResourceApi` subclass** (`vct/api/resource.py` holds the shared
  create/get/list/update/delete/wait logic). Teams and templates (`teams.py`, `templates.py`) are
  about 40 lines each.
- Every object is labelled `managed-by=vcluster-tests` and `test-run=<run id>`. At session start,
  leftovers older than 2 hours (from crashed runs) are deleted. `make clean` deletes all of them.
- Asynchronous state is polled with `wait_until()` (`vct/utils/waits.py`), never `sleep()`.

## Reporting (Allure)

Every run writes results to `allure-results/`. `make report` builds the HTML report and opens it
(needs the [Allure CLI](https://allurereport.org/docs/install/), e.g. `brew install allure`).

- Each API call is a step (`METHOD path`) with the request and response attached, secrets masked.
- Captured logs are attached to each test.
- The *Environment* panel shows the Platform version and URL; pytest markers appear as tags,
  and tests are grouped by feature.

## API coverage

Every run that calls the API writes `api-coverage/api-coverage.md` (and `.json`): which operations
of the management API (`management.loft.sh/v1`) the tests called, with the status codes seen, and
what's still missing in the resources under test. The headline number is also printed at the end of
the run and shown in the Allure *Environment* panel.

- Measured against a snapshot of the spec, `vct/coverage/operations.json` (one operation per
  line), so numbers only change when tests change. After a Platform upgrade: `make refresh-spec`.
- Kubernetes `watch` endpoints are excluded: they are deprecated duplicates of get/list.
- Counts calls made by the tests' API client, not the requests the browser makes in UI tests.

## Response schemas

Every successful response of a `management.loft.sh/v1` object or list is checked against its
schema from the Platform's OpenAPI spec, inside the API client, so every API test, fixture and e2e
setup validates without extra code. A mismatch fails the test with the JSON path of each error:

```
SchemaError: Project doesn't match its schema:
  $.spec.displayName: 5 is not of type 'string'
```

- Schemas of all 138 management kinds are snapshotted in `vct/api/schemas.json` (descriptions
  removed), refreshed together with the coverage snapshot: `make refresh-spec`.
- Checks types, required fields and enums. Fields the spec doesn't list are allowed, as in
  Kubernetes.
- **Known deviations** (`KNOWN_DEVIATIONS` in `vct/api/schema.py`) are tolerated so they
  don't fail every test, and each one has a strict-xfail test using `validate(..., strict=True)`.
  Current one: a project returns `null` for its unset `spec.allowed*` lists; the spec says array.

## Logging

Every API call is logged as `METHOD path -> status (ms)`. Logs appear in the output of failing
tests. Add `--log-level=DEBUG` to include request and response bodies, and `-o log_cli=true` to
stream logs live. Passwords, access keys and tokens are masked (`vct/utils/redact.py`) and
headers are never logged.

## Layout

```
vct/            reusable code ("vcluster-tests"): config, Allure environment
  api/          HTTP client (Playwright APIRequestContext), resources, schema validation
  coverage/     API coverage: spec snapshot, recorder, pytest plugin
  ui/pages/     page objects
  utils/        test data factories, waits, secret masking, leftover cleanup
tests/api/      REST API tests
tests/ui/       browser tests
tests/e2e/      flows across API and UI (arrange via API, act in UI, verify via API)
tests/conftest.py  browser fixtures shared by ui and e2e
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
| `needs_activation` | needs an activated Platform; skipped in CI (see "CI") |

Run a subset: `uv run pytest -m "smoke and not slow"`.

## Roadmap

1. Skeleton and tooling
2. API client, auth and logging
3. Allure reporting
4. Projects API, data factories and cleanup
5. UI foundation (page objects, login state)
6. Virtual clusters and end-to-end lifecycle test
7. API coverage report
8. Parallel runs, random order, retries
9. CI (GitHub Actions)
10. Permission tests, architecture diagram, demo script
11. Response schema validation
12. Teams and vcluster templates
13. Running in Docker ← *this*
