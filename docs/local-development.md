# Local Development

## Prerequisites

- Node.js 24+
- pnpm 10+
- Python 3.12+
- uv
- Docker Desktop or a compatible Docker runtime

## Start Services

```powershell
Copy-Item .env.example .env
docker compose -p agentops up -d postgres
uv run --project services/api alembic -c services/api/alembic.ini upgrade head
uv run --project services/api uvicorn agentops_api.main:app --app-dir services/api/src --host 127.0.0.1 --port 8000
pnpm --filter @agentops/web dev
```

Open `http://127.0.0.1:5173`.

The local Postgres container maps to host port `55432` to avoid conflicts with a machine-level Postgres service on `5432`.

## Verify

```powershell
uv run --project services/api pytest services/api/tests
uv run --project sdks/python pytest sdks/python/tests
pnpm test
pnpm typecheck
pnpm --filter @agentops/web e2e
```
