import { useEffect, useState } from "react";
import { getTraceDetail, type TraceDetail } from "../../api/client";
import { useLocale } from "../../i18n/useLocale";
import { SpanWaterfall } from "./SpanWaterfall";
import { TraceInspector } from "./TraceInspector";

export function TraceDetailPage({ traceId }: { traceId: string }) {
  const { t } = useLocale();
  const [detail, setDetail] = useState<TraceDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void getTraceDetail(traceId)
      .then((nextDetail) => {
        setDetail(nextDetail);
        setError(null);
      })
      .catch((loadError: unknown) => setError(messageFromError(loadError)));
  }, [traceId]);

  if (error) return <div className="panel error-state">{error}</div>;
  if (!detail) return <div className="panel loading">{t("common.loading")}</div>;

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>{t("detail.title")}</h1>
          <p>
            {detail.trace.name} - {detail.trace.external_id}
          </p>
        </div>
        <span className={`status ${detail.trace.status}`}>{detail.trace.status}</span>
      </div>
      <div className="detail-grid">
        <section className="panel">
          <div className="panel-header">
            <h2>{t("detail.waterfall")}</h2>
          </div>
          <SpanWaterfall spans={detail.spans} />
        </section>
        <TraceInspector detail={detail} />
      </div>
    </div>
  );
}

function messageFromError(error: unknown): string {
  return error instanceof Error ? error.message : "API request failed";
}
