# MCP Agent Evaluation and Observability Platform Design

## Status

Approved design direction from the user:

- Users: Agent developers, operations teams, and evaluation teams.
- Integrations: MCP Server, OpenAI Function Calling, and LangGraph.
- Trace granularity: session, model call, tool call, MCP request/response, token usage, duration, and error stack.
- Evaluation scope: tool selection, argument correctness, tool result usage, task completion, and runtime health.
- Evaluation modes: offline dataset replay, rule assertions, and LLM-as-judge through a provider interface.
- Console pages: Trace list, Trace detail, tool statistics, model cost statistics, error analysis, and evaluation reports.
- Storage: Postgres.
- Workspace model: team spaces and project isolation.
- Engineering target: extensible architecture, not a throwaway demo.
- Tech stack: React, TypeScript, Vite, FastAPI, Python SDK, TS SDK.
- Visual direction: simple, spacious, premium, engineering-focused console UI.
- UI language: Chinese / English switcher.

Accepted visual concept:

![Agent observability console concept](./assets/agent-observability-console-concept.png)

## Product Goal

Build an extensible observability and evaluation platform for MCP-based Agent systems. The first release must make it possible to instrument Agent runs, inspect full trace waterfalls, evaluate Function Calling behavior, replay offline datasets, and review explainable reports inside a team/project workspace.

The first release should prioritize a stable trace schema, ingestion protocol, evaluation pipeline, and console experience. Real external LLM-as-judge providers are intentionally deferred behind a provider interface; the first implementation ships with a deterministic mock judge.

## Architecture

The platform is split into six bounded modules:

1. **SDKs**
   - Python SDK is the first complete runtime SDK.
   - TS SDK ships first as protocol types and a light HTTP client.
   - SDKs create traces, spans, tool call records, MCP message records, token usage, duration, errors, and metadata.

2. **FastAPI backend**
   - Owns ingestion, query APIs, evaluation APIs, validation, idempotency, and project scoping.
   - Uses Pydantic v2 schemas at API boundaries.
   - Uses SQLAlchemy 2.x and Alembic for Postgres persistence.

3. **Postgres data layer**
   - Stores teams, projects, API keys, traces, spans, tool calls, MCP messages, datasets, eval cases, eval runs, and eval results.
   - Runtime trace facts are append-oriented and should not be mutated by later evaluations.

4. **Evaluation engine**
   - Runs offline dataset replay.
   - Executes deterministic rule assertions.
   - Calls judge providers through a versioned interface.
   - First release includes a deterministic mock judge.

5. **React console**
   - Vite + React + TypeScript application.
   - Uses a dense but calm engineering-console layout.
   - Supports Chinese / English UI switching from the first release.

6. **Team workspace**
   - Data model includes teams, projects, and API keys.
   - First release uses a development workspace selector rather than full authentication.
   - Auth and RBAC boundaries are reserved in API and schema design for later implementation.

## Repository Shape

Use a small monorepo layout:

```text
apps/
  web/                  React + Vite console
services/
  api/                  FastAPI backend
sdks/
  python/               Python instrumentation SDK
  ts/                   TypeScript protocol client
docs/
  superpowers/
    specs/
    plans/
docker-compose.yml      Local Postgres and backend dependencies
```

The backend and Python SDK use Python tooling. The frontend and TS SDK use Node tooling. The implementation plan may choose `uv` for Python and `pnpm` for Node unless local constraints require otherwise.

## Data Model

Use a span-centric model close to OpenTelemetry concepts, with dedicated tables for Function Calling and MCP details.

Core workspace tables:

- `teams`: team id, name, timestamps.
- `projects`: team id, project name, slug, timestamps.
- `api_keys`: project id, key hash, scopes, timestamps, revoked timestamp.

Trace tables:

- `traces`: project id, external id, session id, name, status, started at, ended at, total tokens, total cost, metadata.
- `spans`: trace id, parent span id, span type, name, status, started at, ended at, duration, input, output, token usage, cost, error, attributes.
- `tool_calls`: span id, provider, tool name, arguments, result, validation status.
- `mcp_messages`: span id, server name, method, request, response, protocol error.

Evaluation tables:

- `eval_datasets`: project id, name, version, metadata.
- `eval_cases`: dataset id, input, expected tools, expected arguments, assertions.
- `eval_runs`: project id, dataset id, judge provider, judge version, status, started at, ended at, pass rate, score summary.
- `eval_results`: eval run id, eval case id, trace id, scores, failures, explanation.

Runtime facts should be preserved. Evaluating the same trace with a new dataset version, assertion version, or judge provider creates a new eval run.

## Ingestion and Query API

First-release ingestion API:

- `POST /v1/traces/batch`
  - Auth: `X-API-Key`.
  - Optional idempotency: `Idempotency-Key`.
  - Accepts trace, span, tool call, and MCP message payloads in one batch.
  - Returns accepted and rejected item details.

First-release query API:

- `GET /v1/traces`
- `GET /v1/traces/{trace_id}`
- `GET /v1/metrics/summary`
- `GET /v1/eval-datasets`
- `POST /v1/eval-runs`
- `GET /v1/eval-runs/{eval_run_id}`

API responses should be scoped to a project. The first release can use a selected project context in development, while preserving API key scoping for ingestion.

## SDK Design

Python SDK first-release API:

- `start_trace()`
- `start_model_span()`
- `start_tool_span()`
- `record_mcp_message()`
- `finish_span()`
- `flush()`

Python integration helpers:

- MCP middleware wrapper records server, method, request, response, duration, and protocol error.
- OpenAI Function Calling wrapper records model request, tool choice, tool arguments, tool result, token usage, and errors.
- LangGraph callback hooks record node spans, parent-child relationships, and selected state metadata.

TS SDK first-release API:

- Protocol TypeScript types matching backend ingestion schemas.
- Light HTTP client for `POST /v1/traces/batch`.
- No deep runtime wrappers in the first release.

## Evaluation Engine

Pipeline:

1. Load an eval dataset and cases.
2. Replay each case or attach an existing trace.
3. Score each case using deterministic rule assertions and the configured judge provider.
4. Write immutable eval run and eval result records.
5. Render report with trace links and failure explanations.

First-release score dimensions:

- `tool_selection`
- `argument_correctness`
- `tool_result_usage`
- `task_completion`
- `runtime_health`

The total score is a weighted aggregate. Reports must retain per-dimension scores, failed assertion details, judge explanation, and trace links.

Judge providers:

- `MockJudgeProvider`: deterministic local implementation for stable development, tests, and demo data.
- `LLMJudgeProvider` interface: reserved for future OpenAI or other model providers.

## React Console

The UI is an application console, not a landing page. It should feel simple, spacious, premium, and useful for daily engineering work.

Visual system:

- Bright neutral page background.
- White or near-white surfaces.
- Charcoal text, cool gray dividers, and one restrained deep teal or blue accent.
- Small semantic colors for success, warning, and error states.
- 6-8px radii.
- Thin borders and minimal shadows.
- No gradient orbs, bokeh, oversized marketing cards, nested cards, stock imagery, or hero sections.
- Dense tables and inspectors are allowed, but spacing must remain readable.

Primary shell:

- Fixed left sidebar with workspace/project switcher.
- Slim top command bar with search, time range, status filters, and language switcher.
- Main content area with metric strip, tables, waterfall views, and inspector panels.

Pages:

- `Overview`: trace count, error rate, average latency, token/cost summary, recent failures.
- `Traces`: trace table with project, status, model, duration, token/cost, tool count, error reason, and filters.
- `Trace Detail`: span waterfall plus right-side inspector for JSON input/output, MCP request/response, token usage, cost, error stack, and metadata.
- `Evaluations`: datasets and eval run list.
- `Evaluation Report`: pass rate, score breakdown, failure reasons, case table, and trace links.
- `Tools`: tool call count, failure rate, average latency, argument validation failures.
- `Costs`: model cost and token trends by project and model.
- `Errors`: grouped error messages, stack summaries, affected traces.
- `Settings`: team, project, and API key basics.

## Internationalization

The first release supports Chinese and English UI switching.

Implementation requirements:

- Top command bar includes a compact `中文 / EN` segmented control.
- Locale is stored in local storage.
- Frontend UI strings come from local dictionaries.
- Backend API payload data, trace metadata, model outputs, tool arguments, and error stack content are not translated.
- Default locale may be Chinese because the current product owner workflow is Chinese.

## Error Handling

Ingestion:

- Validate every item in a batch.
- Accept valid items where possible and return rejected item details.
- Normalize SDK errors into structured error fields.
- Preserve raw error stack where provided.

Evaluation:

- A failed case should not fail the whole eval run.
- Each case result records failure reason and traceback or judge error if applicable.
- Judge provider errors are reported as scorer failures.

Console:

- Show empty, loading, and error states for each major page.
- Trace detail should still render partial spans when some spans contain errors.

## Testing Strategy

Backend:

- Unit tests for Pydantic schemas, ingestion validation, idempotency, and scoring.
- API tests for trace list, trace detail, metrics summary, eval run creation, and eval report retrieval.
- Database tests against local Postgres where practical.

SDK:

- Unit tests for trace/span builders and batch payload shape.
- Integration-style tests for MCP wrapper, Function Calling wrapper, and LangGraph callback hooks using local fakes.

Frontend:

- Component tests for language switcher, trace table formatting, span waterfall rendering, and report score display.
- API client tests with mocked responses.
- Browser verification for the main console layout at desktop and mobile widths.

End-to-end:

- Seed a demo project, ingest sample traces, run a mock evaluation, and verify the console links eval failures back to trace details.

## First Release Scope

In scope:

- Local development monorepo.
- Docker Compose Postgres.
- FastAPI backend.
- React console.
- Python SDK instrumentation.
- TS protocol client.
- Batch trace ingestion.
- Trace list and detail pages.
- Metrics summary.
- Offline eval datasets and mock eval runs.
- Rule assertions and mock judge provider.
- Chinese / English UI switcher.
- Demo seed data.

Out of scope for the first release:

- Full login, RBAC, SSO, billing, and hosted multi-tenant deployment.
- Real OpenAI LLM-as-judge execution.
- Production-grade API key management UI beyond basic project keys.
- Complete TS runtime wrappers for every integration.
- Distributed queue workers unless evaluation runtime proves too slow for the first release.

## Open Decisions for Implementation Planning

- Whether to use background workers for eval runs in the first implementation or run them synchronously behind an API endpoint.
- Whether frontend charts use Recharts or a lighter custom SVG approach.
- Whether the Python SDK package is installable as a local editable package from day one or initially used inside backend tests and examples.

Recommendation: keep eval runs synchronous for the first implementation, use Recharts for charts only where useful, and make the Python SDK installable as an editable local package.
