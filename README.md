# Agent Observability Platform

MCP Agent evaluation and observability platform with full trace capture, Function Calling inspection, and deterministic first-release evaluation reports.

## Local Development

```powershell
Copy-Item .env.example .env
docker compose -p agentops up -d postgres
uv run --project services/api alembic -c services/api/alembic.ini upgrade head
uv sync --project services/api
uv run --project services/api pytest services/api/tests
pnpm install
pnpm verify
```

## Apps

- `services/api`: FastAPI backend.
- `apps/web`: React + Vite console.
- `sdks/python`: Python instrumentation SDK.
- `sdks/ts`: TypeScript protocol client.

The web console runs at `http://127.0.0.1:5173`; the API runs at `http://127.0.0.1:8000`.
