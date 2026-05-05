import { useEffect, useState } from "react";
import { getTraceDetail, type TraceDetail } from "../../api/client";
import { useLocale } from "../../i18n/useLocale";
import { SpanWaterfall } from "./SpanWaterfall";
import { TraceInspector } from "./TraceInspector";

export function TraceDetailPage({ traceId }: { traceId: string }) {
  const { t } = useLocale();
  const [detail, setDetail] = useState<TraceDetail | null>(null);

  useEffect(() => {
    void getTraceDetail(traceId).then(setDetail);
  }, [traceId]);

  if (!detail) return <div className="panel loading">Loading trace...</div>;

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
