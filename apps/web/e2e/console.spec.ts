import { expect, test } from "@playwright/test";

test("console shows traces, language switcher, and eval report", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByText("AgentOps")).toBeVisible();
  await expect(page.getByRole("button", { name: "中文" })).toBeVisible();
  await expect(page.getByRole("button", { name: "EN", exact: true })).toBeVisible();
  await expect(page.getByText("Refund assistant MCP run")).toBeVisible();
  await expect(page.getByText("deepseek-v4-flash").first()).toBeVisible();

  await page.getByRole("button", { name: /Evaluations/ }).click();
  await expect(page.getByText("eval_run_demo_001")).toBeVisible();

  await page.getByRole("button", { name: "EN", exact: true }).click();
  await expect(page.getByPlaceholder("Search traces, tools, or errors")).toBeVisible();
});
