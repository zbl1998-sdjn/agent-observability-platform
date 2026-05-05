import { useEffect, useState } from "react";
import { getTraces, type TraceRow } from "../../api/client";
import { useLocale } from "../../i18n/useLocale";

export function CostsPage() {
  const { t } = useLocale();
  const [traces, setTraces] = useState<TraceRow[]>([]);

  useEffect(() => {
    void getTraces().then((response) => setTraces(response.items));
  }, []);

  const maxCost = Math.max(...traces.map((trace) => trace.total_cost), 0.001);

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>{t("costs.title")}</h1>
          <p>Token and model spend by recent Agent runs.</p>
        </div>
      </div>
      <section className="panel chart-panel">
        <div className="native-chart">
          {traces.map((trace) => (
            <div key={trace.id} className="native-chart-row">
              <span>{trace.model}</span>
              <div className="native-chart-track">
                <div style={{ width: `${Math.max((trace.total_cost / maxCost) * 100, 8)}%` }} />
              </div>
              <strong>${trace.total_cost.toFixed(4)}</strong>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
