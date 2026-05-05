import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LocaleProvider, useLocale } from "../i18n/useLocale";

function Probe() {
  const { locale, t, setLocale } = useLocale();
  return (
    <div>
      <span>{locale}</span>
      <button onClick={() => setLocale("en")}>{t("language.english")}</button>
    </div>
  );
}

describe("LocaleProvider", () => {
  it("renders Chinese by default and exposes English switch text", () => {
    render(
      <LocaleProvider>
        <Probe />
      </LocaleProvider>,
    );

    expect(screen.getByText("zh")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "EN" })).toBeInTheDocument();
  });
});
