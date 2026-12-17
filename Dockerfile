FROM python:3.15-alpine AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.17@sha256:8378047194bd6f361220fb1a9af9cebb3f348ae967f2c7d5997d47fc3dd64fe9 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock LICENSE NOTICE ./
COPY src src
RUN uv sync --frozen --no-dev --no-build --no-install-project \
    && uv build --wheel --no-sources --out-dir /tmp/orchestrator-wheel \
    && uv pip install --python .venv/bin/python --no-index --no-build --no-deps /tmp/orchestrator-wheel/*.whl
FROM python:3.15-alpine
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY LICENSE NOTICE /usr/share/licenses/hypermesh-orchestrator/
ARG SOURCE_SHA
ARG BUILT_AT
LABEL org.opencontainers.image.source="https://github.com/hyperme-sh/hypermesh-orchestrator" \
      org.opencontainers.image.revision="${SOURCE_SHA}" \
      org.opencontainers.image.licenses="Apache-2.0"
USER 65532:65532
ENTRYPOINT ["/app/.venv/bin/hypermesh-orchestrator"]
