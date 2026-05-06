import { expect, test } from "@playwright/test";

test("app loads with Hebrew RTL workbench labels", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByTestId("app-shell")).toBeVisible();
  await expect(page.getByTestId("library-panel")).toBeVisible();
  await expect(page.getByTestId("reader-panel")).toBeVisible();
  await expect(page.getByTestId("right-panel")).toBeVisible();

  await expect(page.getByText("ספריה").first()).toBeVisible();
  await expect(page.getByText("חיפוש").first()).toBeVisible();
  await expect(page.getByText("מקורות וקישורים").first()).toBeVisible();
});
