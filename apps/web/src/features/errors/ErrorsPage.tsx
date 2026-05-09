import { useEffect, useState } from "react";
import { getTraces, type TraceRow } from "../../api/client";
import { useLocale } from "../../i18n/useLocale";

export function ErrorsPage() {
  const { t } = useLocale();
  const [traces, setTraces] = useState<TraceRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void getTraces()
      .then((response) => {
        setTraces(response.items);
        setError(null);
      })
      .catch((loadError: unknown) => setError(messageFromError(loadError)));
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
      {error && <div className="panel error-state">{error}</div>}
      <section className="panel">
        <div className="compact-list">
          {errors.map((trace) => (
            <div key={trace.id} className="list-row static">
              <span>{trace.error_reason}</span>
              <strong>{trace.name}</strong>
            </div>
          ))}
          {errors.length === 0 && <div className="empty-state">{t("common.empty")}</div>}
        </div>
      </section>
    </div>
  );
}

function messageFromError(error: unknown): string {
  return error instanceof Error ? error.message : "API request failed";
}
