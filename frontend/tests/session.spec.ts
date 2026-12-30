import { test, expect, type Page } from '@playwright/test';
import path from 'node:path';
import { readFile } from 'node:fs/promises';

const fixture = path.resolve('tests/fixtures/review-multipage.pdf');
async function open(page: Page) {
  await page.locator('input[accept^="application/pdf"]').setInputFiles(fixture);
  await expect(page.getByRole('status')).toHaveText('Document ready');
  await page.getByRole('button', { name: 'Experimental evidence review' }).click();
  const area = page.getByRole('region', { name: 'Evidence review' });
  await expect(area.getByRole('button', { name: /^Glyph / }).first()).toBeVisible();
  return area;
}
async function download(page: Page, name: string) {
  const [file] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name, exact: true }).click()]);
  return JSON.parse(await readFile(await file.path(), 'utf8'));
}

test('portable sessions restore historical approval only after independent re-review', async ({ page }) => {
  await page.goto('/');
  let area = await open(page);
  const glyphs = area.getByRole('button', { name: /^Glyph / });
  await glyphs.first().click(); await glyphs.nth(1).click();
  await area.getByRole('button', { name: 'Propose group' }).click();
  await area.getByLabel('Reviewed value').fill('0123');
  await glyphs.nth(2).click();
  await area.getByRole('button', { name: 'Link selected glyphs as physical header' }).click();
  await area.getByRole('checkbox').check();
  await area.getByRole('button', { name: 'Accept', exact: true }).click();
  await glyphs.nth(3).click();
  await area.getByRole('button', { name: 'Propose group' }).click();
  await area.getByRole('button', { name: 'Reject', exact: true }).click();
  await glyphs.nth(4).click();
  await area.getByRole('button', { name: 'Propose group' }).click();
  const saved = await download(page, 'Download Review Session');
  expect(saved.groups.map((g: { decision: string }) => g.decision)).toEqual(['approved', 'rejected', 'unreviewed']);
  expect(saved).toMatchObject({ schema: 'rtl-evidence-review-session', version: 1, page_count: 2 });
  expect(saved.groups[0].decision).toBe('approved');
  expect(saved.groups[0].history.some((h: { action: string }) => h.action === 'accepted')).toBeTruthy();
  await page.reload();
  area = await open(page);
  page.once('dialog', d => d.accept());
  await area.getByLabel('Resume Review Session (JSON)').setInputFiles({ name: 'session.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(saved)) });
  await expect(area.getByText('Session restored.', { exact: false })).toBeVisible();
  await area.getByRole('button', { name: /unreviewed/ }).first().click();
  await expect(area.getByText('Imported review is not independently authenticated.', { exact: false })).toBeVisible();
  await expect(area.getByLabel('Reviewed value')).toHaveValue('0123');
  await expect(area.getByRole('checkbox')).not.toBeChecked();
  await expect(area.getByRole('button', { name: 'Accept', exact: true })).toBeDisabled();
  await area.getByText('Review history (latest 200 events)').click();
  await expect(area.getByText(/imported_snapshot · approved/)).toBeVisible();
  expect((await download(page, 'Download approved evidence')).groups).toHaveLength(0);
  await expect(area.getByRole('button', { name: /rejected/ })).toBeVisible();
  await page.screenshot({ path: '../docs/phase092-restored-session.png', fullPage: true });
  await page.getByRole('button', { name: 'Switch to Persian' }).click();
  await page.screenshot({ path: '../docs/phase092-restored-session-fa.png', fullPage: true });
  await page.getByRole('button', { name: 'Switch to English' }).click();
  await area.getByRole('checkbox').check(); await area.getByRole('button', { name: 'Accept', exact: true }).click();
  expect((await download(page, 'Download approved evidence')).groups).toHaveLength(1);
  await area.getByLabel('Reviewed value').fill('0124');
  expect((await download(page, 'Download approved evidence')).groups).toHaveLength(0);
  await area.getByRole('button', { name: 'Next page' }).click();
  await area.getByRole('button', { name: 'Previous page' }).click();
  await area.getByRole('button', { name: /unreviewed/ }).first().click();
  await expect(area.getByLabel('Reviewed value')).toHaveValue('0124');
  let warning = '';
  page.once('dialog', async d => { warning = d.message(); await d.dismiss(); });
  await page.locator('input[accept^="application/pdf"]').setInputFiles(fixture);
  expect(warning).toContain('unsaved');
  await expect(area.getByLabel('Reviewed value')).toHaveValue('0124');
});

test('invalid imports and cancelled confirmation leave current evidence untouched', async ({ page }) => {
  await page.goto('/');
  const area = await open(page);
  await area.getByRole('button', { name: /^Glyph / }).first().click();
  await area.getByRole('button', { name: 'Propose group' }).click();
  await area.getByLabel('Reviewed value').fill('keep me');
  const saved = await download(page, 'Download Review Session');
  const upload = area.getByLabel('Resume Review Session (JSON)');
  const put = async (value: unknown) => upload.setInputFiles({ name: 'session.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(value)) });
  for (const mutate of [
    (s: typeof saved) => { s.version = 2; },
    (s: typeof saved) => { s.source_sha256 = 'f'.repeat(64); },
    (s: typeof saved) => { s.groups[0].glyphs[0].text = 'tampered'; },
    (s: typeof saved) => { s.groups[0].glyphs[0].bbox[0] += 1; },
    (s: typeof saved) => { s.groups.push(structuredClone(s.groups[0])); },
  ]) {
    const bad = structuredClone(saved); mutate(bad); await put(bad);
    await expect(area.getByRole('alert')).toContainText('Could not resume session');
    await expect(area.getByLabel('Reviewed value')).toHaveValue('keep me');
  }
  await upload.setInputFiles({ name: 'broken.json', mimeType: 'application/json', buffer: Buffer.from('{') });
  await expect(area.getByRole('alert')).toContainText('Could not resume session');
  await upload.setInputFiles({ name: 'large.json', mimeType: 'application/json', buffer: Buffer.alloc(2 * 1024 * 1024 + 1) });
  await expect(area.getByRole('alert')).toContainText('2 MiB');
  page.once('dialog', d => d.dismiss());
  await put(saved);
  await expect(area.getByLabel('Reviewed value')).toHaveValue('keep me');
  await page.getByRole('button', { name: 'Switch to Persian' }).click();
  await expect(page.getByLabel('بازیابی نشست بررسی (JSON)')).toBeAttached();
  await expect(page.getByRole('button', { name: 'دریافت نشست بررسی' })).toBeVisible();
});

test('same-looking modified PDF rejects a session from the original source', async ({ page }) => {
  await page.goto('/');
  let area = await open(page);
  await area.getByRole('button', { name: /^Glyph / }).first().click();
  await area.getByRole('button', { name: 'Propose group' }).click();
  const saved = await download(page, 'Download Review Session');
  const modified = Buffer.concat([await readFile(fixture), Buffer.from('\n% synthetic revision\n')]);
  page.once('dialog', d => d.accept());
  await page.locator('input[accept^="application/pdf"]').setInputFiles({ name: 'same-name.pdf', mimeType: 'application/pdf', buffer: modified });
  await expect(page.getByRole('status')).toHaveText('Document ready');
  await page.getByRole('button', { name: 'Experimental evidence review' }).click();
  area = page.getByRole('region', { name: 'Evidence review' });
  await area.getByLabel('Resume Review Session (JSON)').setInputFiles({ name: 'session.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(saved)) });
  await expect(area.getByRole('alert')).toContainText('SHA-256 does not match');
});
