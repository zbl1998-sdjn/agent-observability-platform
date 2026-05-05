import {
  Activity,
  AlertTriangle,
  BarChart3,
  ClipboardCheck,
  Gauge,
  KeyRound,
  Search,
  Settings,
  TerminalSquare,
  WalletCards,
} from "lucide-react";
import { type ReactNode } from "react";
import { LanguageSwitch } from "./LanguageSwitch";
import { useLocale } from "../i18n/useLocale";

export type PageKey =
  | "overview"
  | "traces"
  | "trace-detail"
  | "evaluations"
  | "tools"
  | "costs"
  | "errors"
  | "settings";

const navItems: Array<{ key: PageKey; label: Parameters<ReturnType<typeof useLocale>["t"]>[0]; icon: ReactNode }> = [
  { key: "overview", label: "nav.overview", icon: <Gauge size={17} /> },
  { key: "traces", label: "nav.traces", icon: <Activity size={17} /> },
  { key: "trace-detail", label: "nav.traceDetail", icon: <TerminalSquare size={17} /> },
  { key: "evaluations", label: "nav.evaluations", icon: <ClipboardCheck size={17} /> },
  { key: "tools", label: "nav.tools", icon: <KeyRound size={17} /> },
  { key: "costs", label: "nav.costs", icon: <WalletCards size={17} /> },
  { key: "errors", label: "nav.errors", icon: <AlertTriangle size={17} /> },
  { key: "settings", label: "nav.settings", icon: <Settings size={17} /> },
];

export function AppShell({
  children,
  currentPage,
  onNavigate,
}: {
  children: ReactNode;
  currentPage: PageKey;
  onNavigate: (page: PageKey) => void;
}) {
  const { t } = useLocale();

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">A</div>
          <div>
            <strong>AgentOps</strong>
            <span>MCP Observatory</span>
          </div>
        </div>
        <div className="project-switcher">
          <span>Team</span>
          <strong>Platform Lab</strong>
          <small>demo-agent</small>
        </div>
        <nav className="nav-list">
          {navItems.map((item) => (
            <button
              key={item.key}
              type="button"
              className={currentPage === item.key ? "nav-item active" : "nav-item"}
              onClick={() => onNavigate(item.key)}
            >
              {item.icon}
              <span>{t(item.label)}</span>
            </button>
          ))}
        </nav>
      </aside>
      <main className="main">
        <header className="topbar">
          <label className="search-box">
            <Search size={16} />
            <input aria-label="Search" placeholder={t("shell.search")} />
          </label>
          <div className="topbar-actions">
            <button className="soft-button" type="button">
              <BarChart3 size={16} />
              {t("shell.timeRange")}
            </button>
            <button className="soft-button" type="button">
              {t("shell.status")}
            </button>
            <LanguageSwitch />
          </div>
        </header>
        <section className="content">{children}</section>
      </main>
    </div>
  );
}
