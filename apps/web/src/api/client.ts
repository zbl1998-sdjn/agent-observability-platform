export type TraceStatus = "ok" | "error" | "cancelled" | "timeout";

export interface TraceRow {
  id: string;
  external_id: string;
  name: string;
  status: TraceStatus;
  started_at: string;
  ended_at: string | null;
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
  error?: { type?: string; message?: string; stack?: string };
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

export interface TraceListResponse {
  items: TraceRow[];
  next_cursor: string | null;
  limit: number;
}

export interface TraceListFilters {
  limit?: number;
  cursor?: string | null;
  status?: TraceStatus | "";
  model?: string;
  toolName?: string;
  from?: string;
  to?: string;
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

export interface EvalRunSummary {
  id: string;
  dataset_id: string;
  judge_provider: string;
  judge_version: string;
  status: string;
  pass_rate: number;
  score_summary: Record<string, number>;
  created_at: string | null;
}

export interface ApiKeyRow {
  id: string;
  name: string;
  key_prefix: string;
  scopes: Record<string, boolean>;
  revoked_at: string | null;
  last_used_at: string | null;
  created_at: string | null;
}

export interface ApiKeyCreateResponse extends ApiKeyRow {
  key: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";
const DEV_API_KEY = import.meta.env.VITE_DEV_API_KEY;

async function fetchJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string> | undefined) };
  if (DEV_API_KEY) {
    headers["X-API-Key"] = DEV_API_KEY;
  }
  if (init.body) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  if (!response.ok) {
    throw new ApiError(await errorMessage(response), response.status);
  }
  return (await response.json()) as T;
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: string };
    return body.detail ?? `API request failed with status ${response.status}`;
  } catch {
    return `API request failed with status ${response.status}`;
  }
}

function traceQuery(filters: TraceListFilters = {}): string {
  const params = new URLSearchParams();
  params.set("limit", String(filters.limit ?? 50));
  if (filters.cursor) params.set("cursor", filters.cursor);
  if (filters.status) params.set("status", filters.status);
  if (filters.model?.trim()) params.set("model", filters.model.trim());
  if (filters.toolName?.trim()) params.set("tool_name", filters.toolName.trim());
  if (filters.from) params.set("from", filters.from);
  if (filters.to) params.set("to", filters.to);
  return params.toString();
}

export async function getTraces(filters?: TraceListFilters): Promise<TraceListResponse> {
  return fetchJson(`/v1/traces?${traceQuery(filters)}`);
}

export async function getTraceDetail(traceId: string): Promise<TraceDetail> {
  return fetchJson(`/v1/traces/${traceId}`);
}

export async function getMetricsSummary(filters?: TraceListFilters): Promise<MetricsSummary> {
  return fetchJson(`/v1/metrics/summary?${traceQuery(filters)}`);
}

export async function getEvalReport(): Promise<EvalReport> {
  const runs = await fetchJson<{ items: EvalRunSummary[] }>("/v1/eval-runs");
  const latestRun = runs.items[0];
  if (!latestRun) {
    throw new ApiError("No evaluation runs found", 404);
  }
  return fetchJson(`/v1/eval-runs/${latestRun.id}`);
}

export async function getApiKeys(): Promise<{ items: ApiKeyRow[] }> {
  return fetchJson("/v1/api-keys");
}

export async function createApiKey(name: string): Promise<ApiKeyCreateResponse> {
  return fetchJson("/v1/api-keys", {
    method: "POST",
    body: JSON.stringify({ name, scopes: { "traces:write": true, "traces:read": true } }),
  });
}

export async function revokeApiKey(apiKeyId: string): Promise<ApiKeyRow> {
  return fetchJson(`/v1/api-keys/${apiKeyId}/revoke`, { method: "POST" });
}
