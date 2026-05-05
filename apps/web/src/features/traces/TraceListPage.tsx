import { useEffect, useState } from "react";
import {
  getEvalReport,
  getMetricsSummary,
  getTraceDetail,
  getTraces,
  type EvalReport,
  type MetricsSummary,
  type TraceDetail,
  type TraceRow,
} from "../../api/client";
import { useLocale } from "../../i18n/useLocale";

export function TraceListPage({ onOpenTrace }: { onOpenTrace: (traceId: string) => void }) {
  const { t } = useLocale();
  const [traces, setTraces] = useState<TraceRow[]>([]);
  const [metrics, setMetrics] = useState<MetricsSummary | null>(null);
  const [report, setReport] = useState<EvalReport | null>(null);
  const [detail, setDetail] = useState<TraceDetail | null>(null);

  useEffect(() => {
    void getMetricsSummary().then(setMetrics);
    void getEvalReport().then(setReport);
    void getTraces().then((response) => {
      setTraces(response.items);
      const firstTrace = response.items[0];
      if (firstTrace) {
        void getTraceDetail(firstTrace.id).then(setDetail);
      }
    });
  }, []);

  const openTrace = (traceId: string) => {
    onOpenTrace(traceId);
    void getTraceDetail(traceId).then(setDetail);
  };

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>{t("traces.title")}</h1>
          <p>{t("traces.subtitle")}</p>
        </div>
        <div className="filter-strip">
          <button type="button">{t("traces.filterModel")}</button>
          <button type="button">{t("traces.filterStatus")}</button>
          <button type="button">{t("traces.filterTools")}</button>
        </div>
      </div>
      <div className="metric-grid six">
        <Metric label={t("traces.metricTotal")} value={metrics?.trace_count ?? "-"} />
        <Metric label={t("traces.metricErrorRate")} value={metrics ? `${Math.round(metrics.error_rate * 100)}%` : "-"} tone="danger" />
        <Metric label={t("traces.metricLatency")} value={metrics ? `${metrics.avg_duration_ms}ms` : "-"} />
        <Metric label={t("traces.metricCost")} value={metrics ? `$${metrics.total_cost.toFixed(4)}` : "-"} />
        <Metric label={t("traces.metricEvalPassRate")} value={report ? `${Math.round(report.pass_rate * 100)}%` : "-"} />
        <Metric label={t("traces.metricEvalRuns")} value="1" />
      </div>
      <div className="trace-workspace">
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
                <div key={tool.span_id} className="side-row">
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

function Metric({ label, value, tone }: { label: string; value: string | number; tone?: "danger" }) {
  return (
    <div className={`metric ${tone ?? ""}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}
