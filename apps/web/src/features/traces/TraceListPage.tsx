import { useEffect, useState } from "react";
import {
  getEvalReport,
  getMetricsSummary,
  getTraceDetail,
  getTraces,
  type EvalReport,
  type MetricsSummary,
  type TraceDetail,
  type TraceListFilters,
  type TraceRow,
  type TraceStatus,
} from "../../api/client";
import { useLocale } from "../../i18n/useLocale";

export function TraceListPage({ onOpenTrace }: { onOpenTrace: (traceId: string) => void }) {
  const { t } = useLocale();
  const [traces, setTraces] = useState<TraceRow[]>([]);
  const [metrics, setMetrics] = useState<MetricsSummary | null>(null);
  const [report, setReport] = useState<EvalReport | null>(null);
  const [detail, setDetail] = useState<TraceDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [cursor, setCursor] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<TraceStatus | "">("");
  const [modelFilter, setModelFilter] = useState("");
  const [toolFilter, setToolFilter] = useState("");

  useEffect(() => {
    let active = true;
    const filters: TraceListFilters = {
      limit: 10,
      cursor,
      status: statusFilter,
      model: modelFilter,
      toolName: toolFilter,
    };
    const summaryFilters: TraceListFilters = { ...filters, cursor: null };
    setLoading(true);
    setError(null);
    void Promise.all([getMetricsSummary(summaryFilters), getTraces(filters), optionalEvalReport()])
      .then(([nextMetrics, response, nextReport]) => {
        if (!active) return;
        setMetrics(nextMetrics);
        setReport(nextReport);
        setTraces(response.items);
        setNextCursor(response.next_cursor);
        const firstTrace = response.items[0];
        if (firstTrace) {
          void getTraceDetail(firstTrace.id)
            .then((nextDetail) => {
              if (active) setDetail(nextDetail);
            })
            .catch((detailError: unknown) => {
              if (active) setError(messageFromError(detailError));
            });
        } else {
          setDetail(null);
        }
      })
      .catch((loadError: unknown) => {
        if (active) setError(messageFromError(loadError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [cursor, modelFilter, statusFilter, toolFilter]);

  const openTrace = (traceId: string) => {
    onOpenTrace(traceId);
    void getTraceDetail(traceId)
      .then(setDetail)
      .catch((detailError: unknown) => setError(messageFromError(detailError)));
  };

  const resetCursor = () => setCursor(null);

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>{t("traces.title")}</h1>
          <p>{t("traces.subtitle")}</p>
        </div>
        <div className="filter-strip">
          <select
            aria-label={t("traces.filterStatus")}
            value={statusFilter}
            onChange={(event) => {
              setStatusFilter(event.target.value as TraceStatus | "");
              resetCursor();
            }}
          >
            <option value="">{t("traces.statusAny")}</option>
            <option value="ok">ok</option>
            <option value="error">error</option>
            <option value="cancelled">cancelled</option>
            <option value="timeout">timeout</option>
          </select>
          <input
            aria-label={t("traces.filterModel")}
            placeholder={t("traces.filterModel")}
            value={modelFilter}
            onChange={(event) => {
              setModelFilter(event.target.value);
              resetCursor();
            }}
          />
          <input
            aria-label={t("traces.filterTools")}
            placeholder={t("traces.filterTools")}
            value={toolFilter}
            onChange={(event) => {
              setToolFilter(event.target.value);
              resetCursor();
            }}
          />
        </div>
      </div>
      {error && <div className="panel error-state">{error}</div>}
      <div className="metric-grid six">
        <Metric label={t("traces.metricTotal")} value={metrics?.trace_count ?? "-"} />
        <Metric label={t("traces.metricErrorRate")} value={metrics ? `${Math.round(metrics.error_rate * 100)}%` : "-"} tone="danger" />
        <Metric label={t("traces.metricLatency")} value={metrics ? `${metrics.avg_duration_ms}ms` : "-"} />
        <Metric label={t("traces.metricCost")} value={metrics ? `$${metrics.total_cost.toFixed(4)}` : "-"} />
        <Metric label={t("traces.metricEvalPassRate")} value={report ? `${Math.round(report.pass_rate * 100)}%` : "-"} />
        <Metric label={t("traces.metricEvalRuns")} value={report ? "1" : "-"} />
      </div>
      <div className="trace-workspace">
        <section className="panel table-panel">
          {loading ? (
            <div className="loading">{t("common.loading")}</div>
          ) : traces.length === 0 ? (
            <div className="empty-state">{t("traces.empty")}</div>
          ) : (
            <>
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
                    <tr key={trace.id} onClick={() => openTrace(trace.id)}>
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
              {nextCursor && (
                <button type="button" className="secondary-action" onClick={() => setCursor(nextCursor)}>
                  {t("traces.nextPage")}
                </button>
              )}
            </>
          )}
        </section>
        {detail && (
          <aside className="panel trace-side-panel">
            <div className="panel-header">
              <h2>{detail.trace.external_id}</h2>
              <span className={`status ${detail.trace.status}`}>{detail.trace.status}</span>
            </div>
            <div className="side-section">
              <h3>{t("traces.summary")}</h3>
              <dl>
                <dt>{t("traces.model")}</dt>
                <dd>{detail.trace.model}</dd>
                <dt>{t("traces.duration")}</dt>
                <dd>{detail.trace.duration_ms}ms</dd>
                <dt>{t("traces.cost")}</dt>
                <dd>${detail.trace.total_cost.toFixed(4)}</dd>
              </dl>
            </div>
            <div className="side-section">
              <h3>{t("traces.functionCalls")}</h3>
              {detail.tool_calls.map((tool) => (
                <div key={`${tool.span_id}-${tool.tool_name}`} className="side-row">
                  <span>{tool.tool_name}</span>
                  <strong>{tool.validation_status}</strong>
                </div>
              ))}
            </div>
            <div className="side-section">
              <h3>{t("traces.spanTimeline")}</h3>
              <div className="mini-timeline">
                {detail.spans.map((span) => (
                  <span
                    key={span.id}
                    className={span.status}
                    title={`${span.name} ${span.duration_ms}ms`}
                    style={{ flexGrow: Math.max(span.duration_ms / 250, 1) }}
                  />
                ))}
              </div>
            </div>
          </aside>
        )}
      </div>
    </div>
  );
}

async function optionalEvalReport(): Promise<EvalReport | null> {
  try {
    return await getEvalReport();
  } catch (error) {
    if (error instanceof Error && error.message === "No evaluation runs found") return null;
    throw error;
  }
}

function Metric({ label, value, tone }: { label: string; value: string | number; tone?: "danger" }) {
  return (
    <div className={`metric ${tone ?? ""}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function messageFromError(error: unknown): string {
  return error instanceof Error ? error.message : "API request failed";
}
