import "@testing-library/jest-dom/vitest";
import { afterEach, beforeEach, vi } from "vitest";

const trace = {
  id: "trace_demo_001",
  external_id: "trace_demo_001",
  name: "Refund assistant MCP run",
  status: "error",
  started_at: "2026-05-05T06:20:00Z",
  ended_at: "2026-05-05T06:20:07Z",
  duration_ms: 7020,
  total_tokens: 1840,
  total_cost: 0.0184,
  model: "deepseek-v4-flash",
  tool_count: 1,
  error_reason: "tool_result_usage failed",
};

const traceDetail = {
  trace,
  spans: [
    {
      id: "span_001",
      parent_id: null,
      span_type: "model",
      name: "plan refund response",
      status: "error",
      duration_ms: 1180,
      started_at: "2026-05-05T06:20:00Z",
    },
  ],
  tool_calls: [
    {
      span_id: "span_001",
      provider: "openai",
      tool_name: "lookup_order",
      arguments: { order_id: "A-10045" },
      result: { status: "delivered" },
      validation_status: "valid",
    },
  ],
  mcp_messages: [],
};

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/v1/metrics/summary")) {
        return ok({
          trace_count: 1,
          error_rate: 1,
          total_cost: 0.0184,
          avg_duration_ms: 7020,
          total_tokens: 1840,
        });
      }
      if (url.endsWith("/v1/eval-runs")) {
        return ok({
          items: [
            {
              id: "eval_run_real_001",
              dataset_id: "dataset_real_001",
              judge_provider: "mock",
              judge_version: "deterministic-v1",
              status: "completed",
              pass_rate: 0.5,
              score_summary: { tool_selection: 1 },
              created_at: "2026-05-05T06:20:00Z",
            },
          ],
        });
      }
      if (url.includes("/v1/eval-runs/")) {
        return ok({
          id: "eval_run_real_001",
          dataset_id: "dataset_real_001",
          dataset_name: "Function Calling Regression",
          judge_provider: "mock",
          judge_version: "deterministic-v1",
          status: "completed",
          pass_rate: 0.5,
          score_summary: { tool_selection: 1 },
          results: [
            {
              case_id: "case_refund_lookup",
              case_name: "Refund answer uses lookup_order result",
              trace_id: "trace_demo_001",
              passed: false,
              scores: { tool_selection: 1 },
              total_score: 0.8,
              failures: [{ dimension: "task_completion", message: "Trace failed" }],
              explanation: "Trace failed",
            },
          ],
        });
      }
      if (url.includes("/v1/api-keys")) {
        return ok({
          items: [
            {
              id: "key_001",
              name: "Development key",
              key_prefix: "dev_project",
              scopes: { "traces:read": true, "traces:write": true },
              revoked_at: null,
              last_used_at: "2026-05-05T06:20:00Z",
              created_at: "2026-05-05T06:00:00Z",
            },
          ],
        });
      }
      if (url.includes("/v1/traces/trace_demo_001")) {
        return ok(traceDetail);
      }
      if (url.includes("/v1/traces")) {
        return ok({ items: [trace], next_cursor: null, limit: 50 });
      }
      return { ok: false, status: 404, json: async () => ({ detail: "Not found" }) };
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function ok(body: unknown) {
  return { ok: true, status: 200, json: async () => body };
}
