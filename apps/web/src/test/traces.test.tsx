import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TraceListPage } from "../features/traces/TraceListPage";
import { LocaleProvider } from "../i18n/useLocale";

describe("TraceListPage", () => {
  it("renders trace rows with status and cost", async () => {
    render(
      <LocaleProvider>
        <TraceListPage onOpenTrace={() => undefined} />
      </LocaleProvider>,
    );

    expect(await screen.findByText("Refund assistant MCP run")).toBeInTheDocument();
    expect(screen.getByText("model:deepseek-v4-flash")).toBeInTheDocument();
    expect(screen.getAllByText("deepseek-v4-flash").length).toBeGreaterThan(0);
    expect(screen.getAllByText("$0.0184").length).toBeGreaterThan(0);
    expect(screen.getAllByText("error").length).toBeGreaterThan(0);
    expect(screen.getByText("Trace 总数")).toBeInTheDocument();
    expect(screen.getByText("函数调用")).toBeInTheDocument();
  });
});
