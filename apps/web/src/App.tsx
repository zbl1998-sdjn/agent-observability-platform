import { useState } from "react";
import { AppShell, type PageKey } from "./components/AppShell";
import { CostsPage } from "./features/costs/CostsPage";
import { ErrorsPage } from "./features/errors/ErrorsPage";
import { EvaluationReportPage } from "./features/evals/EvaluationReportPage";
import { OverviewPage } from "./features/overview/OverviewPage";
import { SettingsPage } from "./features/settings/SettingsPage";
import { ToolsPage } from "./features/tools/ToolsPage";
import { TraceDetailPage } from "./features/traces/TraceDetailPage";
import { TraceListPage } from "./features/traces/TraceListPage";

export default function App() {
  const [page, setPage] = useState<PageKey>("traces");
  const [selectedTraceId, setSelectedTraceId] = useState("trace_demo_001");

  return (
    <AppShell currentPage={page} onNavigate={setPage}>
      {page === "overview" && <OverviewPage onOpenTrace={setSelectedTraceId} />}
      {page === "traces" && <TraceListPage onOpenTrace={setSelectedTraceId} />}
      {page === "trace-detail" && <TraceDetailPage traceId={selectedTraceId} />}
      {page === "evaluations" && <EvaluationReportPage />}
      {page === "tools" && <ToolsPage />}
      {page === "costs" && <CostsPage />}
      {page === "errors" && <ErrorsPage />}
      {page === "settings" && <SettingsPage />}
    </AppShell>
  );
}
