import {expect,test} from '@playwright/test';
import {fixtures,mockApi} from './mock';

test('Discover searches Bengali and classifies by category, source and publication date',async ({page})=>{
  await mockApi(page); await page.goto('/discover');
  await expect(page.getByRole('link',{name:fixtures[0].title})).toBeVisible();
  await page.getByRole('button',{name:'প্রযুক্তি',exact:true}).click();
  await expect(page.getByRole('link',{name:fixtures[1].title})).toBeVisible();
  await expect(page.getByRole('link',{name:fixtures[0].title})).toHaveCount(0);
  await page.getByRole('button',{name:'সব বিষয়'}).click();
  await page.getByRole('searchbox').fill('বাংলা অক্ষর');
  await expect(page.getByRole('link',{name:fixtures[0].title})).toBeVisible();
  await expect(page.getByRole('link',{name:fixtures[1].title})).toHaveCount(0);
  await page.getByRole('searchbox').clear();
  await page.getByLabel('প্রকাশক',{exact:true}).selectOption('sample-b');
  await expect(page.getByRole('link',{name:fixtures[2].title})).toBeVisible();
  await page.getByLabel('প্রকাশের শুরু').fill('2026-08-03');
  await expect(page.getByText('এই ফিল্টারে কোনো খবর নেই')).toBeVisible();
});

test('Discover distinguishes a failed request from no stories',async ({page})=>{
  await mockApi(page,{fail:true}); await page.goto('/discover');
  await expect(page.getByRole('alert')).toContainText('তথ্য আনা যায়নি');
  await expect(page.getByRole('button',{name:'আবার চেষ্টা করুন'})).toBeEnabled();
});

test('Publisher explorer exposes verification, links and scoped coverage',async ({page})=>{
  await mockApi(page); await page.goto('/newspapers');
  await expect(page.getByText('যাচাই হয়নি')).toBeVisible();
  await page.getByRole('link',{name:'নমুনা প্রকাশক ক',exact:true}).click();
  await expect(page).toHaveURL(/\/newspapers\/sample-a$/);
  await expect(page.getByRole('heading',{name:'নমুনা প্রকাশক ক',exact:true})).toBeVisible();
  await expect(page.getByRole('link',{name:'প্রকাশকের ওয়েবসাইট'})).toHaveAttribute('href','https://example.com/');
  await page.getByRole('button',{name:'অনুসরণ করুন'}).click();await page.reload();
  await expect(page.getByRole('button',{name:'অনুসরণ করছেন'})).toHaveAttribute('aria-pressed','true');
  await expect(page.getByRole('link',{name:fixtures[0].title})).toBeVisible();
  await expect(page.getByRole('link',{name:fixtures[2].title})).toHaveCount(0);
});

test('Reader preserves attribution, and does not play unavailable audio',async ({page})=>{
  await mockApi(page); await page.goto('/discover');
  await page.getByRole('link',{name:fixtures[0].title}).click();
  await expect(page.getByRole('heading',{name:fixtures[0].title})).toBeVisible();
  await expect(page.getByRole('link',{name:'মূল সংবাদ পড়ুন'})).toHaveAttribute('href',fixtures[0].canonical_url);
  await expect(page.getByText('শুধু অনুমোদিত অংশ দেখানো হচ্ছে।')).toBeVisible();
  await expect(page.getByRole('button',{name:'অডিও নেই'})).toBeDisabled();
  await expect(page.getByRole('link',{name:fixtures[0].source_name_bn})).toBeVisible();
});
