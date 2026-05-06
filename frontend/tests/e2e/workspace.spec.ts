import { expect, test } from "@playwright/test";

const startRef = "Shulchan Arukh, Orach Chayim 1:1";

test("reader tabs can open a source in a new tab and restore after reload", async ({ page }) => {
  await page.goto(`/?ref=${encodeURIComponent(startRef)}`);
  const firstSegment = page.getByTestId("reader-segment").first();
  await expect(firstSegment).toBeVisible();

  await firstSegment.getByTestId("segment-open-new-tab").click();
  await expect(page.getByTestId("workspace-tab")).toHaveCount(2);

  await page.reload();
  await expect(page.getByTestId("workspace-tabs")).toBeVisible();
  await expect(page.getByTestId("workspace-tab")).toHaveCount(2);
  await expect(page.getByTestId("reader-segment").first()).toBeVisible();
});

test("hovering an inline commentary marker shows a preview", async ({ page }) => {
  await page.goto(`/?ref=${encodeURIComponent(startRef)}`);
  const normalText = page.getByTestId("segment-text").first();
  await expect(normalText).toBeVisible();
  await normalText.hover();
  await expect(page.getByTestId("commentary-preview-popover")).toHaveCount(0);

  const marker = page.locator('[data-testid="commentary-marker"][data-commentator="Magen Avraham"]').first();
  await expect(marker).toBeVisible();

  await marker.hover();
  await expect(page.getByTestId("commentary-preview-popover")).toBeVisible();
  await expect(page.getByTestId("commentary-preview-popover")).toContainText(/Magen Avraham|מגן אברהם|1:1/);
});

test("sugya source packet can be created from the current source", async ({ page }) => {
  await page.goto(`/?ref=${encodeURIComponent(startRef)}`);
  await page.getByTestId("reader-segment").first().click();

  const title = `QA Sugya ${Date.now()}`;
  await page.getByTestId("sugya-title-input").fill(title);
  await page.getByTestId("sugya-create").click();
  await expect(page.getByTestId("sugya-sources")).toContainText(title);

  await page.getByTestId("sugya-add-current").click();
  await expect(page.getByTestId("sugya-sources")).toContainText("1:1");

  await page.getByTestId("sugya-export").click();
  await expect(page.getByTestId("sugya-export-path")).toContainText("source_packet.json");
});
