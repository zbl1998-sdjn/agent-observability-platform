import { useEffect, useState } from "react";
import { getMetricsSummary, getTraces, type MetricsSummary, type TraceRow } from "../../api/client";
import { useLocale } from "../../i18n/useLocale";

export function OverviewPage({ onOpenTrace }: { onOpenTrace: (traceId: string) => void }) {
  const { t } = useLocale();
  const [metrics, setMetrics] = useState<MetricsSummary | null>(null);
  const [traces, setTraces] = useState<TraceRow[]>([]);

  useEffect(() => {
    void getMetricsSummary().then(setMetrics);
    void getTraces().then((response) => setTraces(response.items));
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
        </div>
      </section>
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
