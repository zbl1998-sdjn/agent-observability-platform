import { useEffect, useState } from "react";
import { getTraceDetail, getTraces, type ToolCallRow } from "../../api/client";
import { useLocale } from "../../i18n/useLocale";

export function ToolsPage() {
  const { t } = useLocale();
  const [tools, setTools] = useState<ToolCallRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void getTraces()
      .then((response) => Promise.all(response.items.map((trace) => getTraceDetail(trace.id))))
      .then((details) => {
        setTools(details.flatMap((detail) => detail.tool_calls));
        setError(null);
      })
      .catch((loadError: unknown) => setError(messageFromError(loadError)));
  }, []);

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>{t("tools.title")}</h1>
          <p>Tool latency, validation, and provider distribution.</p>
        </div>
      </div>
      {error && <div className="panel error-state">{error}</div>}
      <section className="panel table-panel">
        <table className="data-table">
          <thead>
            <tr>
              <th>Tool</th>
              <th>Provider</th>
              <th>Validation</th>
              <th>Arguments</th>
            </tr>
          </thead>
          <tbody>
            {tools.map((tool) => (
              <tr key={`${tool.span_id}-${tool.tool_name}`}>
                <td>{tool.tool_name}</td>
                <td>{tool.provider}</td>
                <td>{tool.validation_status}</td>
                <td>{JSON.stringify(tool.arguments)}</td>
              </tr>
            ))}
            {tools.length === 0 && (
              <tr>
                <td colSpan={4}>{t("common.empty")}</td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
    </div>
  );
}

function messageFromError(error: unknown): string {
  return error instanceof Error ? error.message : "API request failed";
}
