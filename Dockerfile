# Test runner image: Python, Chromium and the locked dependencies.
# The base image's Playwright version must match uv.lock (it ships the matching browsers).
FROM mcr.microsoft.com/playwright/python:v1.66.1-noble

COPY --from=ghcr.io/astral-sh/uv:0.12.17 /uv /bin/uv

# The venv lives outside /tests, so mounting the repo over /tests (make docker-test) keeps it.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/tmp

WORKDIR /tests
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project && rm /bin/uv

COPY . .

ENTRYPOINT ["pytest"]
