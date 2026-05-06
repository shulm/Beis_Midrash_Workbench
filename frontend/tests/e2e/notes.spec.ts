import { expect, test } from "@playwright/test";

test("notes UI creates and lists a note for the selected ref", async ({ page }) => {
  await page.goto(`/?ref=${encodeURIComponent("Shulchan Arukh, Orach Chayim 1:1")}`);

  const segment = page.getByTestId("reader-segment").first();
  await expect(segment).toBeVisible();
  await segment.click();

  const suffix = Date.now().toString();
  const title = `QA ${suffix}`;
  const body = `QA note body ${suffix}`;

  await page.getByTestId("note-title-input").fill(title);
  await page.getByTestId("note-body-input").fill(body);
  await page.getByTestId("note-submit").click();

  const notesList = page.getByTestId("notes-list");
  await expect(notesList).toContainText(title);
  await expect(notesList).toContainText(body);
});
