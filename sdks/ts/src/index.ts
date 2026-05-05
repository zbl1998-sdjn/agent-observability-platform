export type TraceStatus = "ok" | "error" | "cancelled" | "timeout";
export type SpanType = "session" | "model" | "tool" | "mcp" | "langgraph" | "eval";

export interface TraceIn {
  external_id: string;
  session_id?: string | null;
  name: string;
  status?: TraceStatus;
  started_at: string;
  ended_at?: string | null;
  metadata?: Record<string, unknown>;
}

export interface SpanIn {
  external_id: string;
  trace_external_id: string;
  parent_span_external_id?: string | null;
  span_type: SpanType;
  name: string;
  status?: TraceStatus;
  started_at: string;
  ended_at?: string | null;
  duration_ms?: number | null;
  input?: Record<string, unknown>;
  output?: Record<string, unknown>;
  token_usage?: Record<string, unknown>;
  cost?: string;
  error?: Record<string, unknown> | null;
  attributes?: Record<string, unknown>;
}

export interface ToolCallIn {
  span_external_id: string;
  provider: string;
  tool_name: string;
  arguments?: Record<string, unknown>;
  result?: Record<string, unknown>;
  validation_status?: string;
}

export interface McpMessageIn {
  span_external_id: string;
  server_name: string;
  method: string;
  request?: Record<string, unknown>;
  response?: Record<string, unknown>;
  protocol_error?: Record<string, unknown> | null;
}

export interface TraceBatchIn {
  traces: TraceIn[];
  spans: SpanIn[];
  tool_calls: ToolCallIn[];
  mcp_messages: McpMessageIn[];
}

export interface TraceBatchOut {
  accepted: {
    traces: number;
    spans: number;
    tool_calls: number;
    mcp_messages: number;
  };
  rejected: Array<Record<string, unknown>>;
}

export interface AgentOpsClientOptions {
  baseUrl: string;
  apiKey: string;
  fetchImpl?: typeof fetch;
}

export class AgentOpsClient {
  private readonly baseUrl: string;
  private readonly apiKey: string;
  private readonly fetchImpl: typeof fetch;

  constructor(options: AgentOpsClientOptions) {
    this.baseUrl = options.baseUrl.replace(/\/$/, "");
    this.apiKey = options.apiKey;
    this.fetchImpl = options.fetchImpl ?? fetch;
  }

  async ingestBatch(batch: TraceBatchIn, idempotencyKey?: string): Promise<TraceBatchOut> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      "X-API-Key": this.apiKey,
    };
    if (idempotencyKey) {
      headers["Idempotency-Key"] = idempotencyKey;
    }

    const response = await this.fetchImpl(`${this.baseUrl}/v1/traces/batch`, {
      method: "POST",
      headers,
      body: JSON.stringify(batch),
    });

    if (!response.ok) {
      throw new Error(`Trace ingestion failed with status ${response.status}`);
    }

    return response.json() as Promise<TraceBatchOut>;
  }
}
