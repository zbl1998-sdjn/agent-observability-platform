import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "../App";
import { LocaleProvider } from "../i18n/useLocale";

describe("App shell", () => {
  it("renders the console navigation and language switcher", () => {
    render(
      <LocaleProvider>
        <App />
      </LocaleProvider>,
    );

    expect(screen.getByText("AgentOps")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "中文" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "EN" })).toBeInTheDocument();
    expect(screen.getByText("Trace")).toBeInTheDocument();
  });
});
