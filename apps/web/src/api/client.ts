export interface TraceRow {
  id: string;
  external_id: string;
  name: string;
  status: "ok" | "error" | "cancelled" | "timeout";
  started_at: string;
  ended_at: string;
  duration_ms: number;
  total_tokens: number;
  total_cost: number;
  model: string;
  tool_count: number;
  error_reason: string | null;
}

export interface SpanRow {
  id: string;
  parent_id: string | null;
  span_type: string;
  name: string;
  status: string;
  duration_ms: number;
  started_at: string;
  error?: { type: string; message: string; stack: string };
}

export interface ToolCallRow {
  span_id: string;
  provider: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown>;
  validation_status: string;
}

export interface TraceDetail {
  trace: TraceRow;
  spans: SpanRow[];
  tool_calls: ToolCallRow[];
  mcp_messages: Array<Record<string, unknown>>;
}

export interface MetricsSummary {
  trace_count: number;
  error_rate: number;
  total_cost: number;
  avg_duration_ms: number;
  total_tokens: number;
}

export interface EvalReport {
  id: string;
  dataset_id: string;
  dataset_name: string;
  judge_provider: string;
  judge_version: string;
  status: string;
  pass_rate: number;
  score_summary: Record<string, number>;
  results: Array<{
    case_id: string;
    case_name: string;
    trace_id: string;
    passed: boolean;
    scores: Record<string, number>;
    total_score: number;
    failures: Array<{ dimension: string; message: string }>;
    explanation: string;
  }>;
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";
const DEFAULT_DEMO_MODEL = "deepseek-v4-flash";

const demoTraces: TraceRow[] = [
  {
    id: "trace_demo_001",
    external_id: "trace_demo_001",
    name: "Refund assistant MCP run",
    status: "error",
    started_at: "2026-05-05T06:20:00Z",
    ended_at: "2026-05-05T06:20:07Z",
    duration_ms: 7020,
    total_tokens: 1840,
    total_cost: 0.0184,
    model: DEFAULT_DEMO_MODEL,
    tool_count: 3,
    error_reason: "tool_result_usage failed",
  },
  {
    id: "trace_demo_002",
    external_id: "trace_demo_002",
    name: "Calendar planning LangGraph run",
    status: "ok",
    started_at: "2026-05-05T06:24:00Z",
    ended_at: "2026-05-05T06:24:04Z",
    duration_ms: 4200,
    total_tokens: 1220,
    total_cost: 0.0122,
    model: DEFAULT_DEMO_MODEL,
    tool_count: 2,
    error_reason: null,
  },
  {
    id: "trace_demo_003",
    external_id: "trace_demo_003",
    name: "Knowledge search function call",
    status: "ok",
    started_at: "2026-05-05T06:29:00Z",
    ended_at: "2026-05-05T06:29:03Z",
    duration_ms: 3180,
    total_tokens: 980,
    total_cost: 0.0098,
    model: DEFAULT_DEMO_MODEL,
    tool_count: 1,
    error_reason: null,
  },
];

const demoTraceDetail: TraceDetail = {
  trace: demoTraces[0],
  spans: [
    { id: "span_001", parent_id: null, span_type: "model", name: "plan refund response", status: "ok", duration_ms: 1180, started_at: "2026-05-05T06:20:00Z" },
    { id: "span_002", parent_id: "span_001", span_type: "tool", name: "lookup_order", status: "ok", duration_ms: 820, started_at: "2026-05-05T06:20:01Z" },
    { id: "span_003", parent_id: "span_001", span_type: "mcp", name: "orders.read", status: "ok", duration_ms: 290, started_at: "2026-05-05T06:20:02Z" },
    {
      id: "span_004",
      parent_id: "span_001",
      span_type: "model",
      name: "final answer",
      status: "error",
      duration_ms: 4730,
      started_at: "2026-05-05T06:20:03Z",
      error: { type: "EvaluationMismatch", message: "Model ignored refund_window=false.", stack: "EvaluationMismatch: tool_result_usage failed" },
    },
  ],
  tool_calls: [
    {
      span_id: "span_002",
      provider: "openai",
      tool_name: "lookup_order",
      arguments: { order_id: "A-10045" },
      result: { status: "delivered", refund_window: false },
      validation_status: "valid",
    },
  ],
  mcp_messages: [],
};

const demoEvalReport: EvalReport = {
  id: "eval_run_demo_001",
  dataset_id: "dataset_demo_001",
  dataset_name: "Function Calling Regression",
  judge_provider: "mock",
  judge_version: "deterministic-v1",
  status: "completed",
  pass_rate: 0.5,
  score_summary: {
    tool_selection: 1,
    argument_correctness: 1,
    tool_result_usage: 1,
    task_completion: 0.5,
    runtime_health: 1,
  },
  results: [
    {
      case_id: "case_refund_lookup",
      case_name: "Refund answer uses lookup_order result",
      trace_id: "trace_demo_001",
      passed: false,
      scores: {
        tool_selection: 1,
        argument_correctness: 1,
        tool_result_usage: 1,
        task_completion: 0,
        runtime_health: 1,
      },
      total_score: 0.8,
      failures: [{ dimension: "task_completion", message: "Trace did not complete cleanly." }],
      explanation: "Trace did not complete cleanly.",
    },
  ],
};

async function fetchJson<T>(path: string, fallback: T): Promise<T> {
  if (import.meta.env.MODE === "test") return fallback;
  try {
    const response = await fetch(`${API_BASE_URL}${path}`);
    if (!response.ok) return fallback;
    return (await response.json()) as T;
  } catch {
    return fallback;
  }
}

export async function getTraces(): Promise<{ items: TraceRow[] }> {
  return fetchJson("/v1/traces", { items: demoTraces });
}

export async function getTraceDetail(traceId: string): Promise<TraceDetail> {
  return fetchJson(`/v1/traces/${traceId}`, { ...demoTraceDetail, trace: demoTraces.find((trace) => trace.id === traceId) ?? demoTraces[0] });
}

export async function getMetricsSummary(): Promise<MetricsSummary> {
  return fetchJson("/v1/metrics/summary", {
    trace_count: demoTraces.length,
    error_rate: 0.3333,
    total_cost: 0.0404,
    avg_duration_ms: 4800,
    total_tokens: 4040,
  });
}

export async function getEvalReport(): Promise<EvalReport> {
  return fetchJson("/v1/eval-runs/eval_run_demo_001", demoEvalReport);
}
