import {expect,test} from '@playwright/test';
import {fixtures,mockApi} from './mock';

test('English preferences and dark theme persist, and reader sizing applies',async({page})=>{
  await mockApi(page);await page.goto('/settings');
  await page.getByLabel('ভাষা',{exact:true}).selectOption('en');
  await expect(page.locator('html')).toHaveAttribute('lang','en');
  await page.getByLabel('Theme',{exact:true}).selectOption('dark');
  await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
  await page.reload(); await expect(page.locator('html')).toHaveAttribute('lang','en');
  await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
  await page.goto('/article/1');await expect(page.getByRole('heading',{name:fixtures[0].title})).toBeVisible();
  const copy=page.locator('.reader-copy'); await expect(copy).toHaveCSS('font-size','20px');
  await page.getByRole('button',{name:'Increase text size'}).click();await expect(copy).toHaveCSS('font-size','22px');
});

test('Mobile navigation and planned voices do not suggest available narration',async({page})=>{
  await page.setViewportSize({width:375,height:812}); await mockApi(page); await page.goto('/');
  const nav=page.getByRole('navigation',{name:'মোবাইল নেভিগেশন'});
  await expect(nav.getByRole('link',{name:'হোম'})).toHaveAttribute('aria-current','page');
  await nav.getByRole('link',{name:'সেটিংস'}).click();
  await page.getByRole('link',{name:'পরিকল্পিত কণ্ঠ'}).click();
  await expect(page.getByRole('heading',{name:'আরিফ'})).toBeVisible();
  await expect(page.getByText('পরিকল্পিত',{exact:true})).toHaveCount(4);
  const first=page.getByRole('article').filter({has:page.getByRole('heading',{name:'আরিফ'})});
  await first.getByRole('button',{name:'ভবিষ্যতের জন্য রাখুন'}).click();
  await page.reload();await expect(first.getByRole('button',{name:'ভবিষ্যতের পছন্দ'})).toHaveAttribute('aria-pressed','true');
  await expect(page.getByRole('button',{name:'চালান',exact:true})).toHaveCount(0);
  await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth)).toBe(375);
});

test('Local diagnostics reads health and requests manual refresh',async({page})=>{
  await mockApi(page); await page.goto('/system');
  await expect(page.getByRole('heading',{name:'সিস্টেমের অবস্থা'})).toBeVisible();
  await expect(page.getByText('ডেটাবেস',{exact:true})).toBeVisible();
  const response=page.waitForResponse(r=>r.url().endsWith('/api/v1/system/refresh')&&r.status()===202);
  await page.getByRole('button',{name:'এখনই হালনাগাদ করুন'}).click(); await response;
  await expect(page.getByText('হালনাগাদ শুরু হয়েছে।')).toBeVisible();
});
