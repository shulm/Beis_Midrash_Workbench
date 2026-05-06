import { expect, test } from "@playwright/test";

const baseRef = "Shulchan Arukh, Orach Chayim 1:1";

test("clicking a source updates trusted links in the right sidebar", async ({ page }) => {
  await page.goto(`/?ref=${encodeURIComponent(baseRef)}`);

  const segment = page.locator(`[data-testid="reader-segment"][data-ref="${baseRef}"]`);
  await expect(segment).toBeVisible();
  await segment.click();

  const links = page.getByTestId("right-links").getByRole("button");
  await expect(links.first()).toBeVisible();
});

test("clicking an inline commentary marker opens readable commentary focus", async ({ page }) => {
  await page.goto(`/?ref=${encodeURIComponent(baseRef)}`);

  const marker = page.locator('[data-testid="commentary-marker"][data-commentator="Magen Avraham"]').first();
  await expect(marker).toBeVisible();
  await marker.click();

  const card = page.locator('[data-testid="commentary-card"][data-commentary-ref="Magen Avraham 1:1"]');
  await expect(card).toBeVisible();
  await expect(card).toContainText(/Magen Avraham|1:1/);

  const box = await card.boundingBox();
  const viewport = page.viewportSize();
  expect(box, "focused commentary card should have a layout box").not.toBeNull();
  expect(viewport, "viewport should be available").not.toBeNull();
  expect(box!.y).toBeGreaterThanOrEqual(0);
  expect(box!.y + Math.min(box!.height, 120)).toBeLessThanOrEqual(viewport!.height);
});

test("commentary card opens in a new tab by default", async ({ page }) => {
  await page.goto(`/?ref=${encodeURIComponent(baseRef)}`);

  await page.getByTestId("reader-segment").first().click();
  const firstCard = page.getByTestId("commentary-card").first();
  await expect(firstCard).toBeVisible();
  await firstCard.getByRole("button").first().click();

  await expect(page.getByTestId("workspace-tab")).toHaveCount(2);
  await expect(page.locator(`[data-testid="workspace-tab"][data-tab-ref="${baseRef}"]`)).toBeVisible();
});
