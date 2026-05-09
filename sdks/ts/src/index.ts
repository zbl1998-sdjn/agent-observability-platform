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

export interface StartTraceOptions {
  name: string;
  externalId: string;
  sessionId?: string | null;
  metadata?: Record<string, unknown>;
}

export interface StartSpanOptions {
  traceExternalId: string;
  name: string;
  externalId: string;
  spanType: SpanType;
  parentSpanExternalId?: string | null;
  input?: Record<string, unknown>;
  attributes?: Record<string, unknown>;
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

export class TraceRecorder {
  private traces: TraceIn[] = [];
  private spans: SpanIn[] = [];
  private toolCalls: ToolCallIn[] = [];
  private mcpMessages: McpMessageIn[] = [];

  startTrace(options: StartTraceOptions): TraceContext {
    return new TraceContext(this, options);
  }

  startSpan(options: StartSpanOptions): SpanContext {
    return new SpanContext(this, options);
  }

  recordToolCall(toolCall: ToolCallIn): void {
    this.toolCalls.push({ ...toolCall });
  }

  recordMcpMessage(message: McpMessageIn): void {
    this.mcpMessages.push({ ...message });
  }

  toBatch(): TraceBatchIn {
    return {
      traces: [...this.traces],
      spans: [...this.spans],
      tool_calls: [...this.toolCalls],
      mcp_messages: [...this.mcpMessages],
    };
  }

  async flush(client?: AgentOpsClient, idempotencyKey?: string): Promise<TraceBatchIn> {
    const batch = this.toBatch();
    this.traces = [];
    this.spans = [];
    this.toolCalls = [];
    this.mcpMessages = [];
    if (client && hasBatchData(batch)) {
      await client.ingestBatch(batch, idempotencyKey);
    }
    return batch;
  }

  recordTrace(trace: TraceIn): void {
    this.traces.push(trace);
  }

  recordSpan(span: SpanIn): void {
    this.spans.push(span);
  }
}

export class TraceContext {
  private readonly startedAt = new Date();
  private ended = false;

  constructor(
    private readonly recorder: TraceRecorder,
    private readonly options: StartTraceOptions,
  ) {}

  startModelSpan(name: string, externalId: string): SpanContext {
    return this.recorder.startSpan({
      traceExternalId: this.options.externalId,
      name,
      externalId,
      spanType: "model",
    });
  }

  startToolSpan(name: string, externalId: string): SpanContext {
    return this.recorder.startSpan({
      traceExternalId: this.options.externalId,
      name,
      externalId,
      spanType: "tool",
    });
  }

  recordMcpMessage(message: Omit<McpMessageIn, "span_external_id"> & { spanExternalId: string }): void {
    this.recorder.recordMcpMessage({
      span_external_id: message.spanExternalId,
      server_name: message.server_name,
      method: message.method,
      request: message.request,
      response: message.response,
      protocol_error: message.protocol_error,
    });
  }

  end(error?: unknown): void {
    if (this.ended) return;
    this.ended = true;
    this.recorder.recordTrace({
      external_id: this.options.externalId,
      session_id: this.options.sessionId,
      name: this.options.name,
      status: error ? "error" : "ok",
      started_at: this.startedAt.toISOString(),
      ended_at: new Date().toISOString(),
      metadata: this.options.metadata ?? {},
    });
  }
}

export class SpanContext {
  private readonly startedAt = new Date();
  private output: Record<string, unknown> = {};
  private tokenUsage: Record<string, unknown> = {};
  private cost = "0";
  private ended = false;

  constructor(
    private readonly recorder: TraceRecorder,
    private readonly options: StartSpanOptions,
  ) {}

  setInput(input: Record<string, unknown>): void {
    this.options.input = input;
  }

  setOutput(output: Record<string, unknown>): void {
    this.output = output;
  }

  setTokenUsage(inputTokens: number, outputTokens: number): void {
    this.tokenUsage = {
      input: inputTokens,
      output: outputTokens,
      total: inputTokens + outputTokens,
    };
  }

  setCost(cost: string): void {
    this.cost = cost;
  }

  end(error?: unknown): void {
    if (this.ended) return;
    this.ended = true;
    this.recorder.recordSpan({
      external_id: this.options.externalId,
      trace_external_id: this.options.traceExternalId,
      parent_span_external_id: this.options.parentSpanExternalId,
      span_type: this.options.spanType,
      name: this.options.name,
      status: error ? "error" : "ok",
      started_at: this.startedAt.toISOString(),
      ended_at: new Date().toISOString(),
      duration_ms: Math.max(Date.now() - this.startedAt.getTime(), 0),
      input: this.options.input ?? {},
      output: this.output,
      token_usage: this.tokenUsage,
      cost: this.cost,
      error: error ? errorPayload(error) : null,
      attributes: this.options.attributes ?? {},
    });
  }
}

function hasBatchData(batch: TraceBatchIn): boolean {
  return batch.traces.length + batch.spans.length + batch.tool_calls.length + batch.mcp_messages.length > 0;
}

function errorPayload(error: unknown): Record<string, unknown> {
  if (error instanceof Error) {
    return { type: error.name, message: error.message, stack: error.stack };
  }
  return { type: "Error", message: String(error) };
}
