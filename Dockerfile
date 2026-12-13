FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /bin/uv

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# Dependencies first, from the exact versions in uv.lock, so this layer is
# cached until the lock changes.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-install-project --no-cache

COPY pdf2doc/ ./pdf2doc/
RUN uv sync --locked --no-editable --no-cache

RUN useradd --create-home --shell /bin/false pdf2doc
USER pdf2doc

WORKDIR /data

ENTRYPOINT ["pdf2doc"]
