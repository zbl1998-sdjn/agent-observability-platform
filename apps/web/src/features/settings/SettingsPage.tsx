import { useEffect, useState } from "react";
import { createApiKey, getApiKeys, revokeApiKey, type ApiKeyRow } from "../../api/client";
import { useLocale } from "../../i18n/useLocale";

export function SettingsPage() {
  const { t } = useLocale();
  const [apiKeys, setApiKeys] = useState<ApiKeyRow[]>([]);
  const [newKey, setNewKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void loadKeys();
  }, []);

  const loadKeys = async () => {
    try {
      const response = await getApiKeys();
      setApiKeys(response.items);
      setError(null);
    } catch (loadError) {
      setError(messageFromError(loadError));
    }
  };

  const createKey = async () => {
    try {
      const created = await createApiKey("Console generated key");
      setNewKey(created.key);
      await loadKeys();
    } catch (createError) {
      setError(messageFromError(createError));
    }
  };

  const revokeKey = async (apiKeyId: string) => {
    try {
      await revokeApiKey(apiKeyId);
      await loadKeys();
    } catch (revokeError) {
      setError(messageFromError(revokeError));
    }
  };

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>{t("settings.title")}</h1>
          <p>{t("settings.subtitle")}</p>
        </div>
        <button type="button" className="secondary-action" onClick={createKey}>
          {t("settings.createApiKey")}
        </button>
      </div>
      {error && <div className="panel error-state">{error}</div>}
      {newKey && (
        <section className="panel">
          <div className="panel-header">
            <h2>{t("settings.newApiKey")}</h2>
          </div>
          <code>{newKey}</code>
        </section>
      )}
      <section className="panel table-panel">
        <table className="data-table">
          <thead>
            <tr>
              <th>{t("settings.apiKeyName")}</th>
              <th>{t("settings.apiKeyPrefix")}</th>
              <th>{t("settings.apiKeyScopes")}</th>
              <th>{t("settings.apiKeyLastUsed")}</th>
              <th>{t("settings.apiKeyStatus")}</th>
              <th>{t("settings.apiKeyActions")}</th>
            </tr>
          </thead>
          <tbody>
            {apiKeys.map((apiKey) => (
              <tr key={apiKey.id}>
                <td>{apiKey.name}</td>
                <td>{apiKey.key_prefix}</td>
                <td>{Object.keys(apiKey.scopes).filter((scope) => apiKey.scopes[scope]).join(", ")}</td>
                <td>{apiKey.last_used_at ?? "-"}</td>
                <td>{apiKey.revoked_at ? "revoked" : "active"}</td>
                <td>
                  {!apiKey.revoked_at && (
                    <button type="button" className="link-button" onClick={() => revokeKey(apiKey.id)}>
                      {t("settings.revokeApiKey")}
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {apiKeys.length === 0 && (
              <tr>
                <td colSpan={6}>{t("common.empty")}</td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
    </div>
  );
}

function messageFromError(error: unknown): string {
  return error instanceof Error ? error.message : "API request failed";
}
