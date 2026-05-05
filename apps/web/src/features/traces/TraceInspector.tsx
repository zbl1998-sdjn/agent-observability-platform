import type { ToolCallRow, TraceDetail } from "../../api/client";

export function TraceInspector({ detail }: { detail: TraceDetail }) {
  const firstTool = detail.tool_calls[0];
  const errorSpan = detail.spans.find((span) => span.error);

  return (
    <aside className="inspector">
      <div className="panel-header">
        <h2>Inspector</h2>
      </div>
      <InspectorBlock title="Trace">
        <pre>{JSON.stringify(detail.trace, null, 2)}</pre>
      </InspectorBlock>
      {firstTool && <ToolBlock tool={firstTool} />}
      {errorSpan?.error && (
        <InspectorBlock title="Error stack">
          <pre>{errorSpan.error.stack}</pre>
        </InspectorBlock>
      )}
    </aside>
  );
}

function ToolBlock({ tool }: { tool: ToolCallRow }) {
  return (
    <InspectorBlock title={tool.tool_name}>
      <pre>{JSON.stringify({ arguments: tool.arguments, result: tool.result }, null, 2)}</pre>
    </InspectorBlock>
  );
}

function InspectorBlock({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="inspector-block">
      <h3>{title}</h3>
      {children}
    </section>
  );
}
