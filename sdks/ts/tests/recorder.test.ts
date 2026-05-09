import { describe, expect, it, vi } from "vitest";
import { AgentOpsClient, TraceRecorder } from "../src";

describe("TraceRecorder", () => {
  it("builds trace batches with spans, tool calls, and MCP messages", () => {
    const recorder = new TraceRecorder();
    const trace = recorder.startTrace({ name: "demo", externalId: "trace_ts_001" });
    const span = trace.startModelSpan("model", "span_ts_001");

    span.setTokenUsage(10, 5);
    span.setOutput({ content: "hello" });
    span.end();
    recorder.recordToolCall({
      span_external_id: "span_ts_001",
      provider: "openai",
      tool_name: "lookup_order",
      arguments: { order_id: "A-10045" },
      result: { status: "delivered" },
    });
    trace.recordMcpMessage({
      spanExternalId: "span_ts_001",
      server_name: "orders",
      method: "orders.read",
      request: { order_id: "A-10045" },
      response: { status: "delivered" },
    });
    trace.end();

    const batch = recorder.toBatch();

    expect(batch.traces[0].external_id).toBe("trace_ts_001");
    expect(batch.spans[0].span_type).toBe("model");
    expect(batch.spans[0].token_usage).toEqual({ input: 10, output: 5, total: 15 });
    expect(batch.tool_calls[0].tool_name).toBe("lookup_order");
    expect(batch.mcp_messages[0].method).toBe("orders.read");
  });

  it("flushes to an AgentOpsClient and clears buffered data", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        accepted: { traces: 1, spans: 0, tool_calls: 0, mcp_messages: 0 },
        rejected: [],
      }),
    });
    const client = new AgentOpsClient({
      baseUrl: "http://api.test",
      apiKey: "key",
      fetchImpl: fetchMock,
    });
    const recorder = new TraceRecorder();

    recorder.startTrace({ name: "demo", externalId: "trace_flush_001" }).end();
    const batch = await recorder.flush(client, "batch-1");

    expect(batch.traces[0].external_id).toBe("trace_flush_001");
    expect(recorder.toBatch().traces).toEqual([]);
    expect(fetchMock).toHaveBeenCalledWith(
      "http://api.test/v1/traces/batch",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({ "Idempotency-Key": "batch-1" }),
      }),
    );
  });

  it("records span errors", () => {
    const recorder = new TraceRecorder();
    const trace = recorder.startTrace({ name: "demo", externalId: "trace_error_001" });
    const span = trace.startToolSpan("lookup_order", "span_error_001");

    span.end(new Error("tool failed"));
    trace.end();

    const batch = recorder.toBatch();

    expect(batch.spans[0].status).toBe("error");
    expect(batch.spans[0].error?.message).toBe("tool failed");
  });
});
