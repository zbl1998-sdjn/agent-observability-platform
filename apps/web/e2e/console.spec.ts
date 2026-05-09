import { expect, test } from "@playwright/test";

test("console renders shell and real API error states", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByText("AgentOps")).toBeVisible();
  await expect(page.getByRole("button", { name: "中文" })).toBeVisible();
  await expect(page.getByRole("button", { name: "EN", exact: true })).toBeVisible();
  await expect(page.locator(".error-state").first()).toBeVisible();

  await page.getByRole("button", { name: /Evaluations/ }).click();
  await expect(page.locator(".error-state")).toBeVisible();

  await page.getByRole("button", { name: "EN", exact: true }).click();
  await expect(page.getByPlaceholder("Search traces, tools, or errors")).toBeVisible();
});
