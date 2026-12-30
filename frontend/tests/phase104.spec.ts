import { test, expect } from '@playwright/test';

for (const language of ['en', 'fa'] as const) {
  for (const width of [1440, 390]) {
    test(`navigation and screenshots ${language} ${width}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.emulateMedia({ reducedMotion: 'reduce' });
      await page.goto('/');
      if (language === 'fa') await page.getByRole('button', { name: 'Switch to Persian' }).click();
      await expect(page.locator('html')).toHaveAttribute('dir', language === 'fa' ? 'rtl' : 'ltr');
      await expect(page.locator('body')).toHaveJSProperty('scrollWidth', width);
      if (width === 390) {
        const toggle = page.getByRole('button', { name: language === 'fa' ? 'باز کردن فهرست' : 'Open navigation' });
        await toggle.click();
        await expect(page.getByRole('dialog')).toBeVisible();
        await page.keyboard.press('Escape');
        await expect(page.getByRole('dialog')).not.toBeVisible();
        await expect(toggle).toBeFocused();
      } else {
        await page.getByRole('button', { name: language === 'fa' ? 'جمع کردن ناوبری' : 'Collapse navigation' }).click();
        await page.getByRole('button', { name: language === 'fa' ? 'باز کردن ناوبری' : 'Expand navigation' }).click();
      }
      const faq = page.locator('#faq details').first();
      await faq.locator('summary').focus();
      await page.keyboard.press('Enter');
      await expect(faq).toHaveAttribute('open', '');
      await faq.locator('summary').click();
      await page.evaluate(() => { (document.activeElement as HTMLElement)?.blur(); window.scrollTo({ top: 0, behavior: 'instant' }); });
      await page.screenshot({ path: `../docs/phase104-home-${width}-${language}.png`, fullPage: true, animations: 'disabled' });
      await page.locator('.header-demo').click();
      await expect(page.locator('.document-status')).toContainText(language === 'fa' ? 'سند آماده است' : 'Document ready');
      await expect(page.locator('#session-actions')).toBeVisible();
      await page.screenshot({ path: `../docs/phase104-workspace-${width}-${language}.png`, fullPage: true, animations: 'disabled' });
    });
  }
}
