import { expect, test } from '@playwright/test';
import { mockApi } from './mock';

test('Bengali home presents the editions and an honest empty news state', async ({ page }) => {
  await mockApi(page, { empty: true });
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('lang', 'bn');
  await expect(page.getByRole('heading', { name: 'শুভ সকাল' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'আজকের সকালের সংবাদ' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'আজকের সন্ধ্যার সংবাদ' })).toBeVisible();
  await expect(page.getByText('এখনো কোনো খবর নেই', { exact: true })).toBeVisible();
});
