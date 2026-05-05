import { useEffect, useState } from "react";
import { getTraces, type TraceRow } from "../../api/client";
import { useLocale } from "../../i18n/useLocale";

export function TraceListPage({ onOpenTrace }: { onOpenTrace: (traceId: string) => void }) {
  const { t } = useLocale();
  const [traces, setTraces] = useState<TraceRow[]>([]);

  useEffect(() => {
    void getTraces().then((response) => setTraces(response.items));
  }, []);

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>{t("traces.title")}</h1>
          <p>{t("traces.subtitle")}</p>
        </div>
        <div className="filter-strip">
          <button type="button">model:gpt-4.1</button>
          <button type="button">status:any</button>
          <button type="button">tool calls</button>
        </div>
      </div>
      <section className="panel table-panel">
        <table className="data-table">
          <thead>
            <tr>
              <th>{t("traces.name")}</th>
              <th>{t("traces.status")}</th>
              <th>{t("traces.model")}</th>
              <th>{t("traces.duration")}</th>
              <th>{t("traces.tokens")}</th>
              <th>{t("traces.cost")}</th>
              <th>{t("traces.error")}</th>
            </tr>
          </thead>
          <tbody>
            {traces.map((trace) => (
              <tr key={trace.id} onClick={() => onOpenTrace(trace.id)}>
                <td>
                  <button type="button" className="link-button">
                    {trace.name}
                  </button>
                  <small>{trace.external_id}</small>
                </td>
                <td>
                  <span className={`status ${trace.status}`}>{trace.status}</span>
                </td>
                <td>{trace.model}</td>
                <td>{trace.duration_ms}ms</td>
                <td>{trace.total_tokens.toLocaleString()}</td>
                <td>${trace.total_cost.toFixed(4)}</td>
                <td>{trace.error_reason ?? "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
