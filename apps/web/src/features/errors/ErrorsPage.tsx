import { useEffect, useState } from "react";
import { getTraces, type TraceRow } from "../../api/client";
import { useLocale } from "../../i18n/useLocale";

export function ErrorsPage() {
  const { t } = useLocale();
  const [traces, setTraces] = useState<TraceRow[]>([]);

  useEffect(() => {
    void getTraces().then((response) => setTraces(response.items));
  }, []);

  const errors = traces.filter((trace) => trace.error_reason);

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>{t("errors.title")}</h1>
          <p>Grouped runtime and evaluation failures.</p>
        </div>
      </div>
      <section className="panel">
        <div className="compact-list">
          {errors.map((trace) => (
            <div key={trace.id} className="list-row static">
              <span>{trace.error_reason}</span>
              <strong>{trace.name}</strong>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
