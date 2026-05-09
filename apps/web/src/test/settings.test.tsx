import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SettingsPage } from "../features/settings/SettingsPage";
import { LocaleProvider } from "../i18n/useLocale";

describe("SettingsPage", () => {
  it("renders API key management rows", async () => {
    render(
      <LocaleProvider>
        <SettingsPage />
      </LocaleProvider>,
    );

    expect(await screen.findByText("Development key")).toBeInTheDocument();
    expect(screen.getByText("dev_project")).toBeInTheDocument();
    expect(screen.getByText("创建 API Key")).toBeInTheDocument();
  });
});
