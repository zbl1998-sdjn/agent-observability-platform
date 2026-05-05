import { useLocale } from "../../i18n/useLocale";

export function SettingsPage() {
  const { t } = useLocale();

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>{t("settings.title")}</h1>
          <p>Team, project, and API key basics for local development.</p>
        </div>
      </div>
      <section className="panel settings-grid">
        <div>
          <span>Team</span>
          <strong>Platform Lab</strong>
        </div>
        <div>
          <span>Project</span>
          <strong>demo-agent</strong>
        </div>
        <div>
          <span>API Key</span>
          <strong>dev_********_key</strong>
        </div>
      </section>
    </div>
  );
}
