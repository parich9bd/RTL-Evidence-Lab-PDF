import { test, expect } from '@playwright/test';
import path from 'node:path';

test('account flow in English and Persian on desktop and mobile', async ({ browser }) => {
  for (const [language, mobile] of [['en', false], ['fa', false], ['en', true], ['fa', true]] as const) {
    const context = await browser.newContext({ viewport: mobile ? { width: 390, height: 844 } : { width: 1440, height: 900 } });
    const page = await context.newPage();
    await page.goto('/');
    if (language === 'fa') await page.getByRole('button', { name: 'Switch to Persian' }).click();
    await page.getByRole('button', { name: language === 'fa' ? 'حساب / ورود' : 'Account / Log in' }).click();
    await page.getByRole('button', { name: language === 'fa' ? 'ساخت حساب رایگان' : 'Create a free account' }).click();
    const email = `test-${Date.now()}-${language}-${mobile}@example.com`;
    await page.locator('input[name=email]').fill(email);
    await page.locator('input[name=password]').fill('a secure test password');
    await page.getByRole('button', { name: language === 'fa' ? 'ثبت‌نام' : 'Sign up', exact: true }).click();
    await expect(page.getByText(language === 'fa' ? 'رایگان' : 'Free', { exact: true })).toBeVisible();
    await page.screenshot({ path: path.resolve('../docs/screenshots', `phase11-account-${language}-${mobile ? 'mobile' : 'desktop'}.png`) });
    await page.getByRole('button', { name: language === 'fa' ? 'خروج' : 'Log out', exact: true }).click();
    await expect(page.getByRole('button', { name: language === 'fa' ? 'حساب / ورود' : 'Account / Log in' })).toBeVisible();
    await page.getByRole('button', { name: language === 'fa' ? 'حساب / ورود' : 'Account / Log in' }).click();
    await page.locator('input[name=email]').fill(email);
    await page.locator('input[name=password]').fill('a secure test password');
    await page.getByRole('button', { name: language === 'fa' ? 'ورود' : 'Log in', exact: true }).click();
    await expect(page.getByText(language === 'fa' ? 'رایگان' : 'Free', { exact: true })).toBeVisible();
    await page.getByRole('button', { name: language === 'fa' ? 'خروج' : 'Log out', exact: true }).click();
    await context.close();
  }
});
