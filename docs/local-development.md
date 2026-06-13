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
# Set POSTGRES_PASSWORD plus matching DATABASE_URL and COMPOSE_DATABASE_URL in .env first.
docker compose -p agentops up -d postgres
uv run --project services/api alembic -c services/api/alembic.ini upgrade head
uv run --project services/api uvicorn agentops_api.main:app --app-dir services/api/src --host 127.0.0.1 --port 8000
pnpm --filter @agentops/web dev
```

Run the worker in a separate terminal so queued eval runs are processed:

```powershell
uv run --project services/api python -m agentops_api.worker
```

Open `http://127.0.0.1:5173`.

The local Postgres container maps to host port `55432` to avoid conflicts with a machine-level Postgres service on `5432`.
Use a local throwaway database password in `.env`, then set `DATABASE_URL` for host-run commands and
`COMPOSE_DATABASE_URL` for API/worker containers. For example, if `POSTGRES_PASSWORD` is
`sample-local-db-password`, set `DATABASE_URL` to
`postgresql+psycopg://agentops:sample-local-db-password@localhost:55432/agentops` and
`COMPOSE_DATABASE_URL` to
`postgresql+psycopg://agentops:sample-local-db-password@postgres:5432/agentops`.
The migration seeds a development project API key. Use `dev_project_key` for SDK/API calls locally;
only its peppered HMAC hash is stored in Postgres. The web app intentionally does not bundle this
key by default; set `VITE_DEV_API_KEY=dev_project_key` only for local throwaway browser testing.

Security defaults:
- Eval script targets are disabled unless `EVAL_SCRIPT_TARGETS_ENABLED=true` and
  `EVAL_SCRIPT_COMMAND_ALLOWLIST` contains an exact shell-escaped command string.
- Eval HTTP targets require an explicit egress allowlist. `.test` hosts are reserved for tests.
  Private/link-local/metadata networks are blocked unless a development-only exact URL allowlist
  points at a local smoke endpoint such as `http://127.0.0.1:3000/api/eval/workflow`.
- Sensitive target headers such as `Authorization`, `Cookie`, `X-API-Key`, and
  `X-Eval-Bridge-Key` are rejected in eval run payloads. Use `target.secret_ref` and configure
  `EVAL_HTTP_TARGET_SECRET_REFS_JSON` on the API/worker so secrets stay server-side and out of
  persisted eval jobs.
- LLM judge requests do not follow redirects and use the same egress validation/IP pinning as
  replay targets. Do not send `judge.api_key` in API payloads; use `judge.secret_ref` and configure
  `EVAL_JUDGE_SECRET_REFS_JSON` on the API/worker, for example
  `{"openai-main":{"api_key":"sk_..."}}`.
- Eval results return redacted artifact hashes/summaries only; raw judge prompts and responses are
  not returned by the API and raw judge secrets are never stored in durable eval jobs.
- Production startup refuses `REDACTION_ENABLED=false`.
- Production startup refuses eval script targets even if `EVAL_SCRIPT_TARGETS_ENABLED=true`.
- Eval runs are durable Postgres jobs. The API only enqueues work; `agentops_api.worker` claims
  queued jobs with row locking, retries failures, supports cancellation, and records final status.
- API key hash pepper rotation requires issuing replacement keys or a controlled dual-pepper window.

## Verify

```powershell
uv run --project services/api pytest services/api/tests
uv run --project sdks/python pytest sdks/python/tests
pnpm test
pnpm typecheck
pnpm --filter @agentops/web e2e
```
