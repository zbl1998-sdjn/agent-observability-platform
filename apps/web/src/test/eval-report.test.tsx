import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { EvaluationReportPage } from "../features/evals/EvaluationReportPage";
import { LocaleProvider } from "../i18n/useLocale";

describe("EvaluationReportPage", () => {
  it("renders score breakdown and linked trace", async () => {
    render(
      <LocaleProvider>
        <EvaluationReportPage />
      </LocaleProvider>,
    );

    expect(await screen.findByText("eval_run_demo_001")).toBeInTheDocument();
    expect(screen.getByText("tool_selection")).toBeInTheDocument();
    expect(screen.getByText("trace_demo_001")).toBeInTheDocument();
  });
});
