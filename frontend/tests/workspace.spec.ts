import { test, expect } from '@playwright/test';
import path from 'node:path';
import { readFile } from 'node:fs/promises';

test('loads real extraction, highlights a source and switches language', async ({ page, request }) => {
  await page.goto('/');
  const fixture = path.resolve('../fixtures/pdf/ledger-1.pdf');
  const inspection = await request.post('http://127.0.0.1:8000/api/inspect', { data: await readFile(fixture), headers: { 'Content-Type': 'application/pdf' } });
  expect(inspection.ok()).toBeTruthy();
  const extracted = (await inspection.json()).pages[0];
  await page.locator('input[type=file]').setInputFiles(fixture);
  await expect(page.getByRole('status')).toHaveText('Document ready');
  const values = page.getByRole('region', { name: 'Extracted values' }).getByRole('button');
  await expect(values.first()).toBeVisible();
  const canvas = page.locator('canvas');
  await expect.poll(async () => canvas.evaluate((el: HTMLCanvasElement) => {
    const ctx = el.getContext('2d');
    if (!ctx || el.width < 10 || el.height < 10) return 0;
    const pixels = ctx.getImageData(0, 0, el.width, el.height).data;
    let nonWhite = 0;
    for (let i = 0; i < pixels.length; i += 4) {
      if (pixels[i + 3] && (pixels[i] < 220 || pixels[i + 1] < 220 || pixels[i + 2] < 220)) nonWhite++;
    }
    return nonWhite;
  })).toBeGreaterThan(100);
  await values.first().focus();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('highlight')).toBeVisible();
  const box = await page.getByTestId('highlight').boundingBox();
  const sheet = await canvas.boundingBox();
  expect(box && sheet && box.width > 0 && box.height > 0 && box.x >= sheet.x && box.y >= sheet.y && box.x + box.width <= sheet.x + sheet.width && box.y + box.height <= sheet.y + sheet.height).toBeTruthy();
  if (!box || !sheet) throw new Error('Missing source highlight');
  const [x0, y0, x1, y1] = extracted.cells[0].bbox;
  expect(box.x - sheet.x).toBeCloseTo(sheet.width * x0 / extracted.width, 0);
  expect(box.y - sheet.y).toBeCloseTo(sheet.height * y0 / extracted.height, 0);
  expect(box.width).toBeCloseTo(sheet.width * (x1 - x0) / extracted.width, 0);
  expect(box.height).toBeCloseTo(sheet.height * (y1 - y0) / extracted.height, 0);
  await expect(values.first()).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: 'Switch to Persian' }).click();
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await expect(page.getByText('مقادیر استخراج‌شده')).toBeVisible();
  await page.getByRole('button', { name: 'Switch to English' }).click();
  await expect(page.locator('html')).toHaveAttribute('dir', 'ltr');
  await page.locator('input[type=file]').setInputFiles(path.resolve('../fixtures/phase03/pdf/orchard-1.pdf'));
  await expect(page.getByText('Scanned page · Human review required')).toBeVisible();
});
