import { expect, test } from "@playwright/test";

test("user can search Hebrew text and select a result", async ({ page }) => {
  await page.goto("/");

  const searchInput = page.getByTestId("global-search-input");
  await expect(searchInput).toBeVisible();
  await searchInput.fill("שמע");
  await page.getByTestId("global-search-submit").click();

  const results = page.getByTestId("reader-segment");
  await expect(results.first()).toBeVisible();
  await expect(page.getByText("תוצאות חיפוש")).toBeVisible();

  await results.first().click();
  await expect(page.getByTestId("selected-ref")).not.toContainText("בחר מקור");
});
