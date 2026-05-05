import { useLocale } from "../i18n/useLocale";

export function LanguageSwitch() {
  const { locale, setLocale, t } = useLocale();

  return (
    <div className="segmented" aria-label="Language">
      <button
        className={locale === "zh" ? "active" : ""}
        type="button"
        onClick={() => setLocale("zh")}
      >
        {t("language.chinese")}
      </button>
      <button
        className={locale === "en" ? "active" : ""}
        type="button"
        onClick={() => setLocale("en")}
      >
        {t("language.english")}
      </button>
    </div>
  );
}
