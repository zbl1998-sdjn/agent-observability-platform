FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv

COPY services/api services/api
RUN uv sync --project services/api --frozen --no-dev

EXPOSE 8000

CMD ["uv", "run", "--project", "services/api", "uvicorn", "agentops_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
