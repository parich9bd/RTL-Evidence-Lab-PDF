import { test, expect } from '@playwright/test';

test('account screens in both directions and viewport sizes', async ({ browser }) => {
  for (const [language, mobile] of [['en', false], ['fa', false], ['en', true], ['fa', true]] as const) {
    const context = await browser.newContext({ viewport: mobile ? { width: 390, height: 844 } : { width: 1440, height: 900 } });
    const page = await context.newPage();
    const suffix = `${language}-${mobile ? 'mobile' : 'desktop'}`;
    await page.goto('/');
    if (language === 'fa') await page.getByRole('button', { name: 'Switch to Persian' }).click();
    await page.getByRole('button', { name: language === 'fa' ? 'حساب / ورود' : 'Account / Log in' }).click();
    await expect(page.locator('#account-panel')).toBeVisible();
    await page.screenshot({ path: `../docs/screenshots/account-login-${suffix}.png` });
    await page.getByRole('button', { name: language === 'fa' ? 'ساخت حساب' : 'Create account' }).click();
    await page.screenshot({ path: `../docs/screenshots/account-signup-${suffix}.png` });
    await page.locator('input[name=email]').fill(`synthetic-${language}-${mobile}@example.com`);
    await page.locator('input[name=password]').fill('synthetic test password');
    await page.getByRole('button', { name: language === 'fa' ? 'نمایش' : 'Show' }).click();
    await expect(page.locator('input[name=password]')).toHaveAttribute('type', 'text');
    await page.getByRole('button', { name: language === 'fa' ? 'ثبت‌نام' : 'Sign up', exact: true }).click();
    await page.getByRole('button', { name: language === 'fa' ? 'حساب' : 'Account', exact: true }).click();
    await page.getByRole('button', { name: language === 'fa' ? 'اسناد من' : 'My Documents' }).click();
    await expect(page.locator('.documents-empty')).toBeVisible();
    await page.screenshot({ path: `../docs/screenshots/account-documents-${suffix}.png` });
    await page.getByRole('button', { name: language === 'fa' ? 'حساب' : 'Account', exact: true }).click();
    await page.keyboard.press('Escape');
    await expect(page.getByRole('button', { name: language === 'fa' ? 'حساب' : 'Account', exact: true })).toBeFocused();
    await context.close();
  }
});
