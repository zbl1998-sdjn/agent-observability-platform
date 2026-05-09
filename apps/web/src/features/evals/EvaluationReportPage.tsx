import { useEffect, useState } from "react";
import { getEvalReport, type EvalReport } from "../../api/client";
import { useLocale } from "../../i18n/useLocale";

export function EvaluationReportPage() {
  const { t } = useLocale();
  const [report, setReport] = useState<EvalReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void getEvalReport()
      .then((nextReport) => {
        setReport(nextReport);
        setError(null);
      })
      .catch((loadError: unknown) => setError(messageFromError(loadError)));
  }, []);

  if (error) return <div className="panel error-state">{error}</div>;
  if (!report) return <div className="panel loading">{t("common.loading")}</div>;

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>{t("eval.title")}</h1>
          <p>{t("eval.subtitle")}</p>
        </div>
        <span className="status ok">{report.status}</span>
      </div>
      <div className="metric-grid">
        <div className="metric">
          <span>{t("eval.passRate")}</span>
          <strong>{Math.round(report.pass_rate * 100)}%</strong>
        </div>
        <div className="metric">
          <span>Judge</span>
          <strong>{report.judge_provider}</strong>
        </div>
        <div className="metric">
          <span>Dataset</span>
          <strong>{report.dataset_name}</strong>
        </div>
        <div className="metric">
          <span>Run</span>
          <strong>{report.id}</strong>
        </div>
      </div>
      <section className="panel">
        <div className="panel-header">
          <h2>{t("eval.score")}</h2>
        </div>
        <div className="score-grid">
          {Object.entries(report.score_summary).map(([dimension, score]) => (
            <div key={dimension} className="score-row">
              <span>{dimension}</span>
              <div className="score-track">
                <div style={{ width: `${score * 100}%` }} />
              </div>
              <strong>{Math.round(score * 100)}%</strong>
            </div>
          ))}
        </div>
      </section>
      <section className="panel table-panel">
        <table className="data-table">
          <thead>
            <tr>
              <th>Case</th>
              <th>Trace</th>
              <th>Total</th>
              <th>{t("eval.failures")}</th>
            </tr>
          </thead>
          <tbody>
            {report.results.map((result) => (
              <tr key={result.case_id}>
                <td>
                  {result.case_name}
                  <small>{result.case_id}</small>
                </td>
                <td>{result.trace_id}</td>
                <td>{Math.round(result.total_score * 100)}%</td>
                <td>{result.failures.map((failure) => failure.dimension).join(", ") || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}

function messageFromError(error: unknown): string {
  return error instanceof Error ? error.message : "API request failed";
}
