import { describe, expect, it, vi } from "vitest";
import { AgentOpsClient } from "../src";

describe("AgentOpsClient", () => {
  it("posts a trace batch with api key headers", async () => {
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

    const result = await client.ingestBatch({
      traces: [],
      spans: [],
      tool_calls: [],
      mcp_messages: [],
    });

    expect(result.accepted.traces).toBe(1);
    expect(fetchMock).toHaveBeenCalledWith(
      "http://api.test/v1/traces/batch",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({ "X-API-Key": "key" }),
      }),
    );
  });
});
