# vcluster-tests

UI + API test framework for [vCluster Platform](https://www.vcluster.com/), built with
Python, pytest and Playwright.

- **API tests** of the Platform's management API (`management.loft.sh/v1`), with every response
  validated against its OpenAPI schema and an **API coverage** report.
- **UI tests** with page objects and role-based locators, and **end-to-end** flows that set up data
  through the API and act in the browser.
- Isolated, parallel-safe test data, **Allure** reports, CI on GitHub Actions, and a Docker runner.

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 and the pinned dependencies).
- A running **vCluster Platform** reachable over HTTPS, e.g. port-forwarded to
  `https://localhost:9898`. To install one into the current Kubernetes context (kind, minikube…):
  `ADMIN_PASSWORD=<choose one> scripts/ci/start-platform.sh`.
  A fresh install must be **activated** (one-time code by email) before vclusters, teams and the
  logged-in UI work; without it, run `-m "not needs_activation"`.
- Optional: the [Allure CLI](https://allurereport.org/docs/install/) for `make report`, Docker for
  `make docker-test`.

## Quick start

```bash
make setup             # install pinned dependencies, Chromium, git hooks
cp .env.example .env   # then set ADMIN_PASSWORD
make test-unit         # framework self-tests, no Platform needed
make smoke             # critical-path checks
make test-parallel     # the whole suite, 4 workers (WORKERS=n to change)
make report            # open the Allure report of the last run
```

| Command | What it does |
|---|---|
| `make test` | the whole suite, one process |
| `make test-fast` | everything except tests that create real vclusters (~1 min each) |
| `make test-ci` | parallel + one retry per failed test; `ARGS='...'` for extra pytest arguments |
| `make docker-test` | the suite in Docker: no local Python or browsers needed |
| `make lint` / `make fmt` | ruff + mypy / auto-format |
| `make clean` | delete everything the tests created on the Platform |
| `make refresh-spec` | re-snapshot API operations and schemas (after a Platform upgrade) |

## Configuration

Read from `.env` (git-ignored; see `.env.example`). Variables exported in the shell take precedence.

| Variable | Default | Meaning |
|---|---|---|
| `BASE_URL` | required | Platform URL, e.g. `https://localhost:9898` |
| `ADMIN_PASSWORD` | required | password of the admin user |
| `ADMIN_USER` | `admin` | admin user name |
| `VERIFY_TLS` | `false` | verify the Platform's certificate (local installs are self-signed) |
| `PLATFORM_VERSION` | empty | if set, the run stops unless the Platform reports this version |

A missing required setting stops the run with one message listing all of them.

## Architecture

```mermaid
flowchart LR
    subgraph T["① Tests"]
        direction TB
        tapi["API tests"]
        te2e["E2E tests"]
        tui["UI tests"]
    end

    subgraph F["② Fixtures"]
        direction TB
        fclients["<b>API clients</b><br/>admin · anonymous<br/>restricted user"]
        fdata["<b>Test data</b><br/>projects · vclusters · users<br/>teams · templates<br/>deleted after the test"]
        fbrowser["<b>Browser page</b><br/>logged in once<br/>per session"]
    end

    subgraph V["③ vct package"]
        direction TB
        resources["<b>Resource APIs</b><br/>ResourceApi + one<br/>subclass per resource"]
        client["<b>ApiClient</b><br/>logging · secret masking<br/>Allure steps<br/>schema validation<br/>coverage recording"]
        pages["<b>Page objects</b><br/>role-based locators"]
    end

    P[("<b>vCluster<br/>Platform</b><br/>REST API<br/>web UI")]

    tapi --> fclients
    tapi --> fdata
    te2e --> fdata
    te2e --> fbrowser
    tui --> fbrowser
    fclients --> client
    fdata --> resources
    resources --> client
    fbrowser --> pages
    client -- HTTPS --> P
    pages -- browser --> P
```

| Layer | Where | Responsibility |
|---|---|---|
| ① Tests | `tests/api`, `tests/ui`, `tests/e2e` | *what* is checked: arrange, act, assert. No URLs, selectors or raw HTTP. |
| ② Fixtures | `conftest.py`, `tests/conftest.py` | clients, data and browser sessions, created for the test and cleaned up after it |
| ③ vct | `vct/` | *how*: HTTP, resources, page objects, plus the plugins (coverage) and utilities |

Example: `test_create_project` asks for `project_factory`, which calls `ProjectsApi.create()`,
which sends `POST …/management.loft.sh/v1/projects` through `ApiClient`. That one call is logged,
shown as an Allure step with the (masked) request and response, checked against the `Project`
schema and counted for coverage, without any of it in the test.

**Extending it**: a new resource is a model, a `ResourceApi` subclass (~40 lines, see
`vct/api/teams.py`), a payload builder and a factory fixture. A new screen is a page object.

For a walkthrough of the framework and what it found in the product, see
[docs/demo.md](docs/demo.md).

## Layout

```
vct/                 the framework package ("vcluster-tests")
  api/               ApiClient, ResourceApi and resources, schema validation + schemas.json
  coverage/          API coverage: spec snapshot (operations.json), recorder, pytest plugin
  ui/pages/          page objects
  utils/             test data factories, waits, secret masking, leftover cleanup
  config.py          settings from .env / environment
  reporting.py       Allure environment panel
tests/
  api/  ui/  e2e/    the tests
  unit/              self-tests of the framework (no Platform needed)
  conftest.py        browser fixtures shared by ui and e2e
conftest.py          shared fixtures: config, clients, resources, factories
docs/demo.md         demo script and findings
scripts/ci/          installs a Platform into a cluster (used by CI, works locally)
.github/workflows/   CI
Dockerfile           test runner image (make docker-test)
```

## Test markers

| Marker  | Meaning |
|---------|---------|
| `unit`  | framework self-tests, no Platform needed |
| `smoke` | fast critical-path checks (`make smoke`) |
| `api`   | REST API only |
| `ui`    | drives the browser |
| `e2e`   | mixes API and UI |
| `slow`  | takes over ~30s (e.g. creates a real vcluster) |
| `needs_activation` | needs an activated Platform; skipped in CI (see "CI") |

Run a subset: `uv run pytest -m "smoke and not slow"`.

## Test data

- **Payload builders** (`vct/utils/factories.py`) build valid objects with unique names; tests
  override only what they care about: `project_factory(display_name="Team A")`.
- **Factory fixtures** (`project_factory`, `project`, `vcluster_factory`, `user_factory`,
  `team_factory`, `template_factory`) create through the API and delete what they created after
  the test, pass or fail. If the server created an object but the client then raised (e.g. on a
  schema mismatch), it is still deleted; if the server refused the create (e.g. 409), nothing is,
  so cleanup never touches an object the test didn't create (`create_tracked`).
- **Permissions**: `restricted_api` is a client logged in as a fresh user with no extra rights
  (`user_factory` sets a random password). Permission tests only attempt writes on objects the
  tests created, so a broken permission check can't damage real data.
- Every object is labelled `managed-by=vcluster-tests` and `test-run=<run id>`. At session start,
  leftovers older than 2 hours (from crashed runs) are deleted. `make clean` deletes all of them.
- Asynchronous state is polled with `wait_until()` (`vct/utils/waits.py`), never `sleep()`.

## UI tests

- **Page objects** (`vct/ui/pages/`) locate elements by role and accessible name, the way a user
  or screen reader finds them. The Platform UI is closed source and has almost no `data-testid`s.
- **Login once per session**: `ui_storage_state` logs in through the UI and saves the browser
  state; `page` starts already logged in. Tests that log out use `anon_page` and log in themselves,
  because logout revokes the access key on the server.
- Requests to **third-party hosts are blocked** (the UI loads analytics and widgets).
- **On failure**: a screenshot is attached to the Allure report; the Playwright trace is kept in
  `test-results/` and the report shows the command to open it. Traces are not attached because they
  record typed passwords and tokens.

Watch a run: `uv run pytest -m ui --headed --slowmo 300`.

## Known product defects

Recorded as `xfail(strict=True)`: the test is expected to fail while the defect exists, and starts
failing the run as soon as it's fixed, so a fix can't go unnoticed.

| Defect | Test |
|---|---|
| A vcluster name over 48 characters returns 500 instead of 422 | `test_name_over_max_length_rejected_as_invalid` |
| Login form `<label>`s aren't associated with their inputs (accessibility) | `test_login_fields_have_accessible_labels` |
| A project returns `null` for its unset `spec.allowed*` lists; its schema says array | `test_project_matches_schema_exactly` |

## Parallel runs, random order, retries

- **pytest-xdist**: `make test-parallel` (`-n 4`). Tests are parallel-safe because every test
  creates its own uniquely named data; each worker logs in and keeps its own browser state.
- Tests marked `slow` (they create real vclusters) share one xdist group, so they run one at a time
  on a single worker instead of starting many control planes at once on the shared host cluster.
  Drop the group in `conftest.py` if the host has room.
- **pytest-randomly** shuffles test order on every run, to catch hidden dependencies between tests.
  The seed is printed at the top; repeat an order with `--randomly-seed=<seed>`, or turn it off
  with `-p no:randomly`.
- One **run id** (label `test-run`) is shared by all workers of a run.
- **Retries** (`--reruns 1`) are for CI only (`make test-ci`), never locally. A retried test is
  tagged `retried` in Allure, and its failed attempt is kept under *Retries*: a retry should never
  hide a flaky test.

## API coverage

Every run that calls the API writes `api-coverage/api-coverage.md` (and `.json`): which operations
of the management API the tests called, with the status codes seen, and what's still missing in
the resources under test. The headline number is printed at the end of the run and shown in the
Allure *Environment* panel.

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
- **Known deviations** (`KNOWN_DEVIATIONS` in `vct/api/schema.py`) are tolerated so they don't
  fail every test; each has a strict-xfail test using `validate(..., strict=True)`.

## Reporting (Allure)

Every run writes results to `allure-results/`. `make report` builds the HTML report and opens it.

- Each API call is a step (`METHOD path`) with the request and response attached, secrets masked.
- Captured logs are attached to each test; failed UI tests get a screenshot.
- The *Environment* panel shows the Platform version and URL and the API coverage; pytest markers
  appear as tags, tests are grouped by feature, and retried tests are tagged `retried`.

## Logging

Every API call is logged as `METHOD path -> status (ms)`. Logs appear in the output of failing
tests. Add `--log-level=DEBUG` to include request and response bodies, and `-o log_cli=true` to
stream logs live. Passwords, access keys and tokens are masked (`vct/utils/redact.py`) and headers
are never logged.

## CI (GitHub Actions)

`.github/workflows/tests.yml` runs on every pull request, on pushes to `main`, and on demand:

1. **lint-and-unit**: ruff, mypy, unit tests.
2. **platform**: creates a kind cluster, installs a fresh vCluster Platform with
   `scripts/ci/start-platform.sh`, runs `make test-ci` (parallel, one retry), and publishes the API
   coverage in the job summary. The Allure HTML report, API coverage and Playwright traces are
   uploaded as the `test-reports` artifact.

The admin password is generated per job (the Platform is destroyed with it), so no repository
secrets are needed.

**Activation limit.** A fresh Platform must be activated with a one-time code sent by email before
it allows vclusters, teams or the logged-in UI, which a CI job can't receive. Tests that need an
activated Platform are marked `needs_activation` and skipped in CI; run the full suite locally
against an activated instance (`make test-parallel`). Everything else (auth, projects, users,
templates, permissions, login page, schemas, coverage) runs in CI.

## Running in Docker

Needs only Docker (OrbStack, Docker Desktop or Docker Engine) and a filled-in `.env`:

```bash
make docker-test                              # build the image, run the suite with 4 workers
make docker-test ARGS='-m smoke'              # any pytest arguments
make docker-test WORKERS=2 ARGS='tests/api'
```

- The image (`Dockerfile`) is Microsoft's Playwright Python image, pinned to the Playwright version
  in `uv.lock` so its Chromium matches, plus the locked dependencies (no dev tools).
- **The repo is mounted** into the container: edited tests run without a rebuild (rebuild after
  changing dependencies), and reports land in `allure-results/`, `test-results/` and
  `api-coverage/` as usual, owned by your user. `make report` works afterwards.
- **Settings**: `.env` is read through the mount and is never copied into the image
  (`.dockerignore`). Variables exported in the shell override it.
- **Network**: the container uses the host network, so `https://localhost:9898` reaches the
  port-forwarded Platform. If your Docker doesn't support host networking, run the image yourself
  with `BASE_URL=https://host.docker.internal:9898` (port-forward with `--address 0.0.0.0` on Linux).
- Without the mount the image still runs on its own copy of the tests:
  `docker run --rm --network host --env-file .env vcluster-tests -m smoke`.

## History

Built in small pull requests, each reviewable on its own:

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
13. Running in Docker
14. Package renamed to `vct`, helpers grouped under `utils/`
15. README brought up to date

**Next**: accessibility checks (axe-core) on the main pages; more resources (spaces, project
secrets, which also need their `data` masked); running the full suite in CI once the Platform can
be activated without an emailed code (e.g. a license key).
