# Agent Observability Platform

MCP Agent evaluation and observability platform with full trace capture, Function Calling inspection, and deterministic first-release evaluation reports.

## Local Development

```powershell
Copy-Item .env.example .env
# Set POSTGRES_PASSWORD plus matching DATABASE_URL and COMPOSE_DATABASE_URL in .env first.
docker compose -p agentops up -d postgres
uv run --project services/api alembic -c services/api/alembic.ini upgrade head
uv sync --project services/api
uv run --project services/api pytest services/api/tests
pnpm install
pnpm verify
```

## One-click Docker Compose

```powershell
$env:COMPOSE_BAKE="false" # Recommended on Windows paths with non-ASCII characters.
Copy-Item .env.example .env
# Set POSTGRES_PASSWORD, DATABASE_URL, and COMPOSE_DATABASE_URL in .env before starting.
docker compose -p agentops up --build
```

The compose stack starts Postgres, runs API migrations before launching FastAPI, starts the web
console, and keeps a worker online for durable eval jobs and trace retention cleanup.
The web console is available at `http://127.0.0.1:5173` and calls the API at
`http://127.0.0.1:8000`. Project API keys are not bundled into the browser build; use a backend
session/proxy for real deployments, or set `VITE_DEV_API_KEY` only for local throwaway testing.

The initial migration seeds a development team, project, and hashed API key for local use. The
matching local key is `dev_project_key`; the database stores only its peppered HMAC hash.
Use a local throwaway database password in `.env`; the compose stack refuses to start when the
database password or container database URL is not set explicitly.

## Apps

- `services/api`: FastAPI backend.
- `apps/web`: React + Vite console.
- `sdks/python`: Python instrumentation SDK.
- `sdks/ts`: TypeScript protocol client.

The web console runs at `http://127.0.0.1:5173`; the API runs at `http://127.0.0.1:8000`.
