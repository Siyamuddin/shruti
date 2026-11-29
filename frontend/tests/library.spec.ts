import {expect,test} from '@playwright/test';
import {fixtures,mockApi} from './mock';

test('A saved article persists across a page refresh and can be removed',async({page})=>{
  await mockApi(page); await page.goto('/article/1');
  await expect(page.getByRole('button',{name:'সংরক্ষণ করুন'})).toBeEnabled();
  await page.getByRole('button',{name:'সংরক্ষণ করুন'}).click();
  await expect(page.getByRole('button',{name:'সংরক্ষণ সরান'})).toHaveAttribute('aria-pressed','true');
  await page.goto('/library'); await expect(page.getByRole('link',{name:fixtures[0].title})).toBeVisible();
  await page.reload(); await expect(page.getByRole('link',{name:fixtures[0].title})).toBeVisible();
  await page.getByRole('button',{name:'সংরক্ষণ সরান'}).click();
  await expect(page.getByText('কোনো খবর সংরক্ষণ করা হয়নি')).toBeVisible();
});

test('Queue keeps manual ordering and removes by queue item ID',async({page})=>{
  await mockApi(page);
  for(const id of [1,2]){await page.goto(`/article/${id}`);await page.getByRole('button',{name:'সারিতে রাখুন'}).click();await expect(page.getByRole('button',{name:'সারিতে আছে'})).toBeDisabled();}
  await page.goto('/library?view=queue');
  const rows=page.getByRole('list',{name:'শোনার সারি'}).getByRole('listitem');
  await expect(rows.first()).toContainText(fixtures[0].title);
  await rows.nth(1).getByRole('button',{name:'উপরে তুলুন'}).click();
  await expect(rows.first()).toContainText(fixtures[1].title);
  await page.reload(); await expect(rows.first()).toContainText(fixtures[1].title);
  await rows.first().getByRole('button',{name:'সারি থেকে সরান'}).click();
  await expect(rows).toHaveCount(1);await expect(rows.first()).toContainText(fixtures[0].title);
});
