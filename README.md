# Agent Observability Platform

MCP Agent evaluation and observability platform with full trace capture, Function Calling inspection, and deterministic first-release evaluation reports.

## Local Development

```powershell
Copy-Item .env.example .env
docker compose up -d postgres
uv sync --project services/api
uv run --project services/api pytest
pnpm install
pnpm verify
```

## Apps

- `services/api`: FastAPI backend.
- `apps/web`: React + Vite console.
- `sdks/python`: Python instrumentation SDK.
- `sdks/ts`: TypeScript protocol client.
