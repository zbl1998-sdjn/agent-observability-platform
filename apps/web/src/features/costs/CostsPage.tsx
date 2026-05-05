import { useEffect, useState } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { getTraces, type TraceRow } from "../../api/client";
import { useLocale } from "../../i18n/useLocale";

export function CostsPage() {
  const { t } = useLocale();
  const [traces, setTraces] = useState<TraceRow[]>([]);

  useEffect(() => {
    void getTraces().then((response) => setTraces(response.items));
  }, []);

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>{t("costs.title")}</h1>
          <p>Token and model spend by recent Agent runs.</p>
        </div>
      </div>
      <section className="panel chart-panel">
        <ResponsiveContainer width="100%" height={280}>
          <BarChart data={traces}>
            <XAxis dataKey="model" tickLine={false} axisLine={false} />
            <YAxis tickLine={false} axisLine={false} />
            <Tooltip />
            <Bar dataKey="total_cost" fill="#0f766e" radius={[6, 6, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </section>
    </div>
  );
}
