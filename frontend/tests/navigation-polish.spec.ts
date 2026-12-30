import { test, expect } from '@playwright/test';

for (const language of ['en', 'fa'] as const) {
  for (const width of [1440, 390]) {
    test(`navigation links and keyboard access ${language} ${width}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto('/');
      if (language === 'fa') await page.getByRole('button', { name: 'Switch to Persian' }).click();
      await expect(page.locator('.header-nav').getByRole('link', { name: 'GitHub' })).toHaveCount(0);
      const footerLink = page.locator('.site-footer').getByRole('link', { name: 'GitHub', exact: true });
      await expect(footerLink).toHaveAttribute('href', 'https://github.com/parich9bd/RTL-Evidence-Lab-PDF');
      await expect(footerLink.locator('svg')).toHaveAttribute('aria-hidden', 'true');
      if (width === 390) await page.getByRole('button', { name: language === 'fa' ? 'باز کردن فهرست' : 'Open navigation' }).click();
      const nav = width === 390 ? page.getByRole('dialog') : page.locator('.desktop-sidebar');
      const github = nav.getByRole('link', { name: 'GitHub', exact: true });
      await expect(github).toBeVisible();
      await expect(github).toHaveAttribute('href', 'https://github.com/parich9bd/RTL-Evidence-Lab-PDF');
      await expect(github.locator('svg')).toHaveAttribute('aria-hidden', 'true');
      const schema = nav.getByRole('button', { name: language === 'fa' ? 'ساختار خروجی' : 'Output Schema' });
      await expect(schema.locator('svg')).toBeVisible();
      await schema.focus();
      await page.keyboard.press('Enter');
      await expect(page.locator('#output-schema')).toBeInViewport();
      if (width === 390) await expect(page.getByRole('dialog')).not.toBeVisible();
      await expect(page.locator('body')).toHaveJSProperty('scrollWidth', width);
    });
  }
}
