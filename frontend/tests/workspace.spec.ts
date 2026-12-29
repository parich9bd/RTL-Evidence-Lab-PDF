import { test, expect } from '@playwright/test';
import path from 'node:path';

test('loads real extraction, highlights a source and switches language', async ({ page }) => {
  await page.goto('/');
  await page.locator('input[type=file]').setInputFiles(path.resolve('../fixtures/pdf/ledger-1.pdf'));
  await expect(page.getByRole('status')).toHaveText('Document ready');
  const values = page.getByRole('region', { name: 'Extracted values' }).getByRole('button');
  await expect(values.first()).toBeVisible();
  await values.first().focus();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('highlight')).toBeVisible();
  await expect(values.first()).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: 'Switch to Persian' }).click();
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await expect(page.getByText('مقادیر استخراج‌شده')).toBeVisible();
  await page.locator('input[type=file]').setInputFiles(path.resolve('../fixtures/phase03/pdf/orchard-1.pdf'));
  await expect(page.getByText('صفحه اسکن‌شده · بررسی انسانی لازم است')).toBeVisible();
});
