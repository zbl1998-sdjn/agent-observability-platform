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
    expect(screen.getByText("$0.0184")).toBeInTheDocument();
    expect(screen.getByText("error")).toBeInTheDocument();
  });
});
