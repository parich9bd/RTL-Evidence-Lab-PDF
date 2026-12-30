import { test, expect } from '@playwright/test';
import sample from '../public/demo/approved-evidence.json';

for (const lang of ['en', 'fa'] as const) {
  for (const width of [390, 1440]) test(`home ${lang} ${width}`, async ({ page, context }) => {
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await page.setViewportSize({ width, height: 900 });
    await page.goto('/');
    if (lang === 'fa') await page.getByRole('button', { name: 'Switch to Persian' }).click();
    await expect(page.locator('.workflow-figure')).toBeVisible();
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await page.getByRole('button', { name: lang === 'fa' ? 'کپی بخش نمونه' : 'Copy excerpt' }).click();
    await expect(page.getByRole('status').filter({ hasText: lang === 'fa' ? 'کپی شد' : 'Copied' })).toBeVisible();
    const copied = JSON.parse(await page.evaluate(() => navigator.clipboard.readText()));
    expect(copied.original).toBe(sample.groups[0].original);
    expect(copied.value).toBe(sample.groups[0].value);
    await page.screenshot({ path: `../docs/phase102-home-${width}-${lang}.png`, fullPage: true, animations: 'disabled' });
  });
}

test('animation reaches its final state, replays and honours reduced motion', async ({ page }) => {
  await page.goto('/');
  const result = page.locator('.animation-json');
  await expect.poll(() => result.evaluate(el => getComputedStyle(el).opacity), { timeout: 6000 }).toBe('1');
  await page.getByRole('button', { name: 'Replay animation' }).click();
  await expect.poll(() => result.evaluate(el => getComputedStyle(el).opacity)).toBe('0');
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await expect(result).toHaveCSS('opacity', '1');
  await expect(result).toHaveCSS('animation-name', 'none');
});
