import type { SpanRow } from "../../api/client";

export function SpanWaterfall({ spans }: { spans: SpanRow[] }) {
  const maxDuration = Math.max(...spans.map((span) => span.duration_ms), 1);

  return (
    <div className="waterfall">
      {spans.map((span) => (
        <div key={span.id} className="waterfall-row">
          <div className="span-label" style={{ paddingLeft: span.parent_id ? 24 : 0 }}>
            <span className={`span-dot ${span.status}`} />
            <div>
              <strong>{span.name}</strong>
              <small>{span.span_type}</small>
            </div>
          </div>
          <div className="duration-track">
            <div
              className={`duration-bar ${span.status}`}
              style={{ width: `${Math.max((span.duration_ms / maxDuration) * 100, 8)}%` }}
            />
          </div>
          <span className="duration-value">{span.duration_ms}ms</span>
        </div>
      ))}
    </div>
  );
}
