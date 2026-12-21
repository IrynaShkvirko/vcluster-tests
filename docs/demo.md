# Demo script (about 15 minutes)

A walkthrough of the framework for presenting it. Each step lists what to show and what to say.

## 0. Before the demo

- Platform running and port-forwarded; `.env` filled in.
- `make test-fast` passed once (warms up Chromium and the Platform).
- Allure report from a full run ready: `make test-parallel && make report`.

## 1. The problem (1 min)

vCluster Platform manages virtual Kubernetes clusters through a web UI and a Kubernetes-style
REST API. The UI is closed source and has almost no test ids. The goal: a framework that tests
both, stays fast and isolated, and shows clearly what it covers.

## 2. Architecture (2 min)

Show the diagram in the README.

- Layers: tests say *what* is checked; fixtures provide data and sessions; the framework knows
  *how* (HTTP, pages).
- One tool for both layers: Playwright drives the browser and sends the API requests.
- Scaling: a new resource = model + `ResourceApi` subclass + factory (`framework/api/resource.py`).

## 3. Live run (3 min)

```bash
make test-fast          # ~30s: API, UI, unit; no real vclusters
make report             # Allure
```

In the Allure report, show:

- an API test: every call is a step with the request and response attached; passwords and keys
  are `***`
- the *Environment* panel: Platform version and **API coverage**
- a known-defect test shown as an expected failure (xfail), e.g. `test_project_matches_schema_exactly`

Then `cat api-coverage/api-coverage.md`: operations covered per resource, the status codes seen,
and what's missing.

## 4. Code to show (3 min)

| File | Point |
|---|---|
| `framework/api/client.py` | one place for logging, masking, Allure steps, coverage recording, schema checks |
| `conftest.py` → `project_factory` | test data with unique names, labels and cleanup after the test |
| `framework/ui/pages/login_page.py` | role locators; the comment on why not `get_by_label` |
| `tests/e2e/test_vcluster_lifecycle.py` | arrange through the API, act in the UI, verify through the API |
| `framework/cleanup.py` | labels + sweep for data left by crashed runs |

## 5. Stories: what building it uncovered (3 min)

**Framework bugs caught by the framework's own design**

- *Shared cookies.* Login sets a `loft_access_key` cookie valid for 10 years. With one shared HTTP
  context, every "anonymous" request after a login was silently authenticated: a request with no
  token returned 201 instead of 401. Fixed by giving each client its own context; a regression
  test guards it.
- *A flaky test found by random parallel runs.* `test_delete_project` asserted an in-between
  "deleting" state. If DELETE arrives before the controller adds its cleanup finalizer, the project
  is gone at once. It failed about 1 run in 5 with `-n 4`; now it asserts only the end state.
- *Leaked test data found by the cleanup check.* When schema validation was added, a create whose
  response failed validation left the project behind: the factory recorded the name only after a
  successful create. Factories now record it before the request.

**Product findings**

| Finding | How the suite records it |
|---|---|
| vcluster name over 48 characters returns **500** instead of 422 | `xfail(strict=True)` + 48-char boundary test |
| Login form `<label>`s not associated with their inputs (accessibility) | `xfail(strict=True)` |
| A project returns `null` for 4 unset list fields; its own OpenAPI schema says array (breaks generated clients in typed languages) | found by schema validation; tolerated + `xfail(strict=True)` |
| A team accepts a user name that doesn't exist (a typo goes unnoticed) | test pins the behavior |
| Team membership grants project access about a second later (asynchronous), read-only | test waits for it, then checks a write is 403 |
| Unknown template or cluster **accepted (201)**, failure reported later in status | test asserts the async `Failed` / `TemplateNotFound` |
| Failed login returns **400**, not 401; same message for unknown user and wrong password | tests pin the behavior (no user enumeration) |
| **Logout revokes the access key on the server** (good) | test checks the old key gets 401 |
| A user without rights is refused (403), and sees only themselves in the user list (good) | `tests/api/test_permissions.py` |
| The UI loads third-party trackers | blocked in tests |
| A fresh install must be activated by an emailed one-time code | CI runs the tests that don't need it (`needs_activation`) |

**Strict xfail** means the test fails as soon as the defect is fixed, so a fix can't go unnoticed.

## 6. CI and parallel runs (1 min)

- `.github/workflows/tests.yml`: lint and unit tests, then a fresh Platform in kind, then the
  suite; Allure report and traces as artifacts; coverage in the job summary.
- No secrets: the admin password is generated per job.
- `make test-parallel`: 4 workers, random order; tests that create real vclusters share one
  worker so the cluster isn't overloaded.

## 7. What's next (1 min)

- More resources (spaces, project secrets) through `ResourceApi`; secrets also need their `data`
  masked in logs and reports.
- Accessibility checks (axe-core) on the main pages.
- A path to activate the Platform in CI (license key from vCluster), to run the full suite there.
