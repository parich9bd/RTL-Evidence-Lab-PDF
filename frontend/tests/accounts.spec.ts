import { test, expect } from '@playwright/test';

test('account flow in English and Persian on desktop and mobile', async ({ browser }) => {
  for (const [language, mobile] of [['en', false], ['fa', false], ['en', true], ['fa', true]] as const) {
    const context = await browser.newContext({ viewport: mobile ? { width: 390, height: 844 } : { width: 1440, height: 900 } });
    const page = await context.newPage();
    await page.goto('/');
    if (language === 'fa') await page.getByRole('button', { name: 'Switch to Persian' }).click();
    await page.getByRole('button', { name: language === 'fa' ? 'حساب / ورود' : 'Account / Log in' }).click();
    await page.getByRole('button', { name: language === 'fa' ? 'ساخت حساب' : 'Create account' }).click();
    const email = `test-${Date.now()}-${language}-${mobile}@example.com`;
    await page.locator('input[name=email]').fill(email);
    await page.locator('input[name=password]').fill('a secure test password');
    await page.getByRole('button', { name: language === 'fa' ? 'ثبت‌نام' : 'Sign up', exact: true }).click();
    await page.getByRole('button', { name: language === 'fa' ? 'حساب' : 'Account', exact: true }).click();
    await expect(page.getByText(email, { exact: true })).toBeVisible();
    await page.getByRole('button', { name: language === 'fa' ? 'خروج' : 'Log out', exact: true }).click();
    await expect(page.getByRole('button', { name: language === 'fa' ? 'حساب / ورود' : 'Account / Log in' })).toBeVisible();
    if (mobile) { await context.close(); continue; }
    await page.getByRole('button', { name: language === 'fa' ? 'حساب / ورود' : 'Account / Log in' }).click();
    await page.locator('input[name=email]').fill(email);
    await page.locator('input[name=password]').fill('a secure test password');
    await page.getByRole('button', { name: language === 'fa' ? 'ورود' : 'Log in', exact: true }).click();
    await page.getByRole('button', { name: language === 'fa' ? 'حساب' : 'Account', exact: true }).click();
    await expect(page.getByText(email, { exact: true })).toBeVisible();
    await page.getByRole('button', { name: language === 'fa' ? 'خروج' : 'Log out', exact: true }).click();
    await context.close();
  }
});
