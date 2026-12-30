import { test, expect, type Page } from '@playwright/test';
import path from 'node:path';
import { readFile } from 'node:fs/promises';
import sample from '../public/demo/approved-evidence.json';

type Glyph = { text: string; bbox: number[]; provenance: { object_index: number } };
const fixture = path.resolve('../fixtures/phase093/demo.pdf');
async function exported(page: Page, name: string) {
  const [file] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name, exact: true }).click()]);
  return JSON.parse(await readFile(await file.path(), 'utf8'));
}
for (const language of ['en', 'fa'] as const) test(`synthetic demo and portable review in ${language}`, async ({ page, request }) => {
  const fa = language === 'fa';
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto('/');
  if (fa) await page.getByRole('button', { name: 'Switch to Persian' }).click();
  await expect(page.locator('html')).toHaveAttribute('dir', fa ? 'rtl' : 'ltr');
  await page.screenshot({ path: `../docs/phase101-home-desktop-${language}.png`, fullPage: true, animations: 'disabled' });
  await page.getByRole('button', { name: fa ? 'آزمایش PDF نمونه' : 'Try sample PDF' }).click();
  const area = page.getByRole('region', { name: fa ? 'بررسی شواهد' : 'Evidence review' });
  const raw = await request.post('http://127.0.0.1:18000/api/evidence/1', { data: await readFile(fixture), headers: { 'Content-Type': 'application/pdf' } });
  const data = await raw.json();
  const inside = (g: Glyph, box: number[]) => g.bbox[0] >= box[0] && g.bbox[1] >= box[1] && g.bbox[2] <= box[2] && g.bbox[3] <= box[3];
  const values: Glyph[] = data.glyphs.filter((g: Glyph) => inside(g, [50,120,110,155]));
  const headers: Glyph[] = data.glyphs.filter((g: Glyph) => inside(g, [50,80,130,110]));
  expect(values.map(g => g.text).join('')).toBe('0012');
  const glyph = (g: Glyph) => area.getByRole('button', { name: `Glyph ${g.text} ${g.provenance.object_index}`, exact: true });
  await expect(glyph(values[0])).toBeVisible();
  const box = await glyph(values[0]).boundingBox(); const sheet = await area.locator('canvas').boundingBox();
  expect(box && sheet).toBeTruthy();
  if (!box || !sheet) throw new Error('Missing canvas or overlay');
  expect(box.x - sheet.x).toBeCloseTo(sheet.width * values[0].bbox[0] / data.width, 0);
  expect(box.y - sheet.y).toBeCloseTo(sheet.height * values[0].bbox[1] / data.height, 0);
  await glyph(values[0]).focus(); await page.keyboard.press('Enter');
  for (const g of values.slice(1)) await glyph(g).click();
  await area.getByRole('button', { name: fa ? 'پیشنهاد گروه' : 'Propose group' }).click();
  await area.getByLabel(fa ? 'مقدار بازبینی‌شده' : 'Reviewed value').fill('0013');
  for (const g of headers) await glyph(g).click();
  await area.getByRole('button', { name: fa ? 'پیوند نویسه‌های انتخاب‌شده به عنوان' : 'Link selected glyphs as physical header' }).click();
  for (const g of values) await glyph(g).click();
  await page.screenshot({ path: `../docs/phase101-workspace-desktop-${language}.png`, fullPage: true, animations: 'disabled' });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: `../docs/phase101-workspace-mobile-${language}.png`, fullPage: true, animations: 'disabled' });
  await page.setViewportSize({ width: 1440, height: 1000 });
  // Simulated test clicks check the review gates; this is not human verification.
  const accept = area.getByRole('button', { name: fa ? 'پذیرش' : 'Accept', exact: true });
  await expect(accept).toBeDisabled();
  await area.getByRole('button', { name: fa ? 'رد' : 'Reject', exact: true }).click();
  expect((await exported(page, fa ? 'دریافت شواهد تأییدشده' : 'Download approved evidence')).groups).toHaveLength(0);
  await area.getByRole('checkbox').check(); await accept.click();
  const reviewed = await exported(page, fa ? 'دریافت شواهد تأییدشده' : 'Download approved evidence');
  expect({ ...reviewed.groups[0], id: sample.groups[0].id }).toEqual(sample.groups[0]); expect(reviewed.document_id).toBe(sample.document_id);
  expect(reviewed.groups[0].original).toBe('0012'); expect(reviewed.groups[0].value).toBe('0013');
  expect(reviewed.groups[0].header.map((g: Glyph) => g.text).join('')).toBe('Count A');
  await page.screenshot({ path: `../docs/phase101-export-desktop-${language}.png`, fullPage: true, animations: 'disabled' });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: `../docs/phase101-export-mobile-${language}.png`, fullPage: true, animations: 'disabled' });
  await page.setViewportSize({ width: 1440, height: 1000 });
  const session = await exported(page, fa ? 'دریافت نشست بررسی' : 'Download Review Session');
  await page.reload();
  if (fa) await page.getByRole('button', { name: 'Switch to Persian' }).click();
  await page.getByRole('button', { name: fa ? 'آزمایش PDF نمونه' : 'Try sample PDF' }).click();
  page.once('dialog', d => d.accept());
  await area.getByLabel(fa ? 'بازیابی نشست بررسی (JSON)' : 'Resume Review Session (JSON)').setInputFiles({ name: 'session.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(session)) });
  await expect(area.getByText(fa ? 'نشست بازیابی شد.' : 'Session restored.', { exact: false })).toBeVisible();
  await area.getByRole('button', { name: fa ? /بررسی‌نشده/ : /unreviewed/ }).first().click();
  await expect(accept).toBeDisabled();
  expect((await exported(page, fa ? 'دریافت شواهد تأییدشده' : 'Download approved evidence')).groups).toHaveLength(0);
  await area.getByRole('checkbox').check(); await accept.click();
  expect((await exported(page, fa ? 'دریافت شواهد تأییدشده' : 'Download approved evidence')).groups).toHaveLength(1);
  page.once('dialog', d => d.accept());
  await area.getByRole('button', { name: fa ? 'حذف گروه' : 'Remove group' }).click();
  expect((await exported(page, fa ? 'دریافت شواهد تأییدشده' : 'Download approved evidence')).groups).toHaveLength(0);
});

test('responsive layouts and reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  for (const width of [390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 }); await page.goto('/');
    const duration = await page.locator('.button-primary').first().evaluate(el => getComputedStyle(el).animationDuration);
    expect(parseFloat(duration)).toBeLessThanOrEqual(0.01);
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await page.getByRole('button', { name: 'Try sample PDF' }).click();
    const area = page.getByRole('region', { name: 'Evidence review' });
    await expect(area).toBeVisible();
    await area.getByRole('button', { name: /^Glyph / }).first().click();
    await area.getByRole('button', { name: 'Propose group' }).click();
    await expect(area.getByLabel('Reviewed value')).toBeVisible();
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await page.getByRole('button', { name: 'Switch to Persian' }).click();
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  }
});

for (const language of ['en', 'fa'] as const) test(`mobile home ${language}`, async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  if (language === 'fa') await page.getByRole('button', { name: 'Switch to Persian' }).click();
  await expect(page.locator('.upload-control')).toBeInViewport();
  await expect(page.locator('h1')).toBeVisible();
  await page.screenshot({ path: `../docs/phase101-home-mobile-${language}.png`, fullPage: true, animations: 'disabled' });
});
