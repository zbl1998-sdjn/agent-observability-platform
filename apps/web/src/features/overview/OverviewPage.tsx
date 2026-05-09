import { useEffect, useState } from "react";
import { getMetricsSummary, getTraces, type MetricsSummary, type TraceRow } from "../../api/client";
import { useLocale } from "../../i18n/useLocale";

export function OverviewPage({ onOpenTrace }: { onOpenTrace: (traceId: string) => void }) {
  const { t } = useLocale();
  const [metrics, setMetrics] = useState<MetricsSummary | null>(null);
  const [traces, setTraces] = useState<TraceRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([getMetricsSummary(), getTraces()])
      .then(([nextMetrics, response]) => {
        setMetrics(nextMetrics);
        setTraces(response.items);
        setError(null);
      })
      .catch((loadError: unknown) => setError(messageFromError(loadError)));
  }, []);

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>{t("overview.title")}</h1>
          <p>{t("overview.subtitle")}</p>
        </div>
      </div>
      <div className="metric-grid">
        <Metric label="Traces" value={metrics?.trace_count ?? "-"} />
        <Metric label="Error rate" value={metrics ? `${Math.round(metrics.error_rate * 100)}%` : "-"} tone="danger" />
        <Metric label="Avg latency" value={metrics ? `${metrics.avg_duration_ms}ms` : "-"} />
        <Metric label="Cost" value={metrics ? `$${metrics.total_cost.toFixed(4)}` : "-"} />
      </div>
      {error && <div className="panel error-state">{error}</div>}
      <section className="panel">
        <div className="panel-header">
          <h2>Recent failures</h2>
        </div>
        <div className="compact-list">
          {traces.filter((trace) => trace.status !== "ok").map((trace) => (
            <button key={trace.id} type="button" onClick={() => onOpenTrace(trace.id)} className="list-row">
              <span>{trace.name}</span>
              <strong>{trace.error_reason}</strong>
            </button>
          ))}
          {traces.length === 0 && <div className="empty-state">{t("common.empty")}</div>}
        </div>
      </section>
    </div>
  );
}

function messageFromError(error: unknown): string {
  return error instanceof Error ? error.message : "API request failed";
}

function Metric({ label, value, tone }: { label: string; value: string | number; tone?: "danger" }) {
  return (
    <div className={`metric ${tone ?? ""}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}
