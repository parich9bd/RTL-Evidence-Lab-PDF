import { test, expect, type Page } from '@playwright/test';
import path from 'node:path';
import { readFile } from 'node:fs/promises';
import { readFileSync } from 'node:fs';

const fixture = path.resolve('../fixtures/phase093/demo.pdf');
const truth = JSON.parse(readFileSync(path.resolve('../fixtures/phase093/truth.json'), 'utf8'));
type Glyph = { id: string; text: string; bbox: number[]; provenance: { object_index: number } };
async function save(page: Page, button: string) {
  const [file] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: button, exact: true }).click()]);
  return JSON.parse(await readFile(await file.path(), 'utf8'));
}
function inside(glyph: Glyph, region: number[]) {
  const [x0, y0, x1, y1] = glyph.bbox;
  return x0 >= region[0] && y0 >= region[1] && x1 <= region[2] && y1 <= region[3];
}

test('synthetic truth drives review, resume, revocation and confirmed removal', async ({ page, request }) => {
  const bytes = await readFile(fixture);
  const raw = await request.post('http://127.0.0.1:18000/api/evidence/1', { data: bytes, headers: { 'Content-Type': 'application/pdf' } });
  expect(raw.ok()).toBeTruthy();
  const evidence = await raw.json();
  const value = evidence.glyphs.filter((g: Glyph) => inside(g, truth.pages[0].value_region));
  const header = evidence.glyphs.filter((g: Glyph) => inside(g, truth.pages[0].header_region));
  expect(value.map((g: Glyph) => g.text).join('')).toBe(truth.pages[0].value);
  expect(header.map((g: Glyph) => g.text).join('')).toBe(truth.pages[0].header);
  await page.goto('/');
  await page.locator('input[accept^="application/pdf"]').setInputFiles(fixture);
  await expect(page.getByRole('status')).toHaveText('Document ready');
  await page.getByRole('button', { name: 'Experimental evidence review' }).click();
  const area = page.getByRole('region', { name: 'Evidence review' });
  const glyph = (g: Glyph) => area.getByRole('button', { name: `Glyph ${g.text} ${g.provenance.object_index}`, exact: true });
  await expect(glyph(value[0])).toBeVisible();
  await glyph(value[0]).focus(); await expect(glyph(value[0])).toBeFocused(); await page.keyboard.press('Enter');
  for (const g of value.slice(1)) await glyph(g).click();
  await area.getByRole('button', { name: 'Propose group' }).click();
  await expect(area.getByText('Original:', { exact: false })).toContainText(truth.pages[0].value);
  await area.getByLabel('Reviewed value').fill(truth.pages[0].example_corrected_value);
  for (const g of header) await glyph(g).click();
  await area.getByRole('button', { name: 'Link selected glyphs as physical header' }).click();
  await expect(area.getByText('Physical header:', { exact: false })).toContainText(truth.pages[0].header);
  await expect(area.getByRole('button', { name: 'Accept', exact: true })).toBeDisabled();
  await expect(area.getByText('Unresolved · review required')).toBeVisible();
  expect((await save(page, 'Download approved evidence')).groups).toHaveLength(0);
  // These screenshots deliberately show an unresolved synthetic proposal; no automated action is human verification.
  for (const g of value) await glyph(g).click();
  await page.screenshot({ path: '../docs/phase093-demo-en.png', fullPage: true });
  await page.getByRole('button', { name: 'Switch to Persian' }).click();
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await page.screenshot({ path: '../docs/phase093-demo-fa.png', fullPage: true });
  await page.getByRole('button', { name: 'Switch to English' }).click();
  // The following clicks simulate a reviewer solely to test the application's state transitions.
  await area.getByRole('checkbox').check();
  await area.getByRole('button', { name: 'Accept', exact: true }).click();
  const exported = await save(page, 'Download approved evidence');
  expect(exported.groups).toHaveLength(1);
  expect(exported.groups[0]).toMatchObject({ original: truth.pages[0].value, value: truth.pages[0].example_corrected_value, decision: 'approved' });
  expect(exported.groups[0].header.map((g: Glyph) => g.text).join('')).toBe(truth.pages[0].header);
  const session = await save(page, 'Download Review Session');
  await area.getByRole('button', { name: 'Next page' }).click();
  await expect(area.getByText('2 / 2')).toBeVisible();
  const second = await request.post('http://127.0.0.1:18000/api/evidence/2', { data: bytes, headers: { 'Content-Type': 'application/pdf' } });
  const page2 = await second.json();
  expect(page2.glyphs.filter((g: Glyph) => inside(g, truth.pages[1].value_region)).map((g: Glyph) => g.text).join('')).toBe(truth.pages[1].value);
  await area.getByRole('button', { name: 'Previous page' }).click();
  await page.reload();
  await page.locator('input[accept^="application/pdf"]').setInputFiles(fixture);
  await page.getByRole('button', { name: 'Experimental evidence review' }).click();
  page.once('dialog', d => d.accept());
  await area.getByLabel('Resume Review Session (JSON)').setInputFiles({ name: 'demo-session.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(session)) });
  await expect(area.getByText('Session restored.', { exact: false })).toBeVisible();
  await area.getByRole('button', { name: /unreviewed/ }).first().click();
  expect((await save(page, 'Download approved evidence')).groups).toHaveLength(0);
  await area.getByRole('checkbox').check(); await area.getByRole('button', { name: 'Accept', exact: true }).click();
  expect((await save(page, 'Download approved evidence')).groups).toHaveLength(1);
  await area.getByLabel('Reviewed value').fill('0014');
  expect((await save(page, 'Download approved evidence')).groups).toHaveLength(0);
  await area.getByRole('button', { name: 'Accept', exact: true }).click();
  expect((await save(page, 'Download approved evidence')).groups).toHaveLength(1);
  page.once('dialog', d => d.dismiss());
  await area.getByRole('button', { name: 'Remove group' }).click();
  await expect(area.getByLabel('Reviewed value')).toHaveValue('0014');
  expect((await save(page, 'Download approved evidence')).groups).toHaveLength(1);
  page.once('dialog', d => d.accept());
  await area.getByRole('button', { name: 'Remove group' }).click();
  expect((await save(page, 'Download Review Session')).groups).toHaveLength(0);
  expect((await save(page, 'Download approved evidence')).groups).toHaveLength(0);
});

test('responsive layout and keyboard controls remain usable', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await expect(page.getByText('Choose a PDF to inspect its evidence.').first()).toBeVisible();
  await page.locator('input[accept^="application/pdf"]').setInputFiles(fixture);
  await page.getByRole('button', { name: 'Experimental evidence review' }).click();
  await expect(page.getByText('Session size:', { exact: false })).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.getByRole('button', { name: 'Switch to Persian' }).click();
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  const resume = page.getByLabel('بازیابی نشست بررسی (JSON)');
  await resume.focus(); await expect(resume).toBeFocused();
});

test('near-limit session warns and confirmed removal reduces its size', async ({ page }) => {
  await page.goto('/');
  await page.locator('input[accept^="application/pdf"]').setInputFiles(fixture);
  await page.getByRole('button', { name: 'Experimental evidence review' }).click();
  const area = page.getByRole('region', { name: 'Evidence review' });
  await area.getByRole('button', { name: /^Glyph / }).first().click();
  await area.getByRole('button', { name: 'Propose group' }).click();
  const session = await save(page, 'Download Review Session');
  const sample = session.groups[0].history[0];
  session.groups[0].history = Array.from({ length: 180 }, () => ({ ...sample, action: 'edited', value: 'x'.repeat(10000) }));
  const data = Buffer.from(JSON.stringify(session));
  expect(data.length).toBeLessThan(2 * 1024 * 1024);
  page.once('dialog', d => d.accept());
  await area.getByLabel('Resume Review Session (JSON)').setInputFiles({ name: 'large-valid.json', mimeType: 'application/json', buffer: data });
  await expect(area.getByText('Near the limit;', { exact: false })).toBeVisible();
  await area.getByRole('button', { name: /unreviewed/ }).first().click();
  page.once('dialog', d => d.accept());
  await area.getByRole('button', { name: 'Remove group' }).click();
  await expect(area.getByText('Near the limit;', { exact: false })).toHaveCount(0);
  expect((await save(page, 'Download Review Session')).groups).toHaveLength(0);
});
