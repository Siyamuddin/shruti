import {expect,test} from '@playwright/test';
import {fixtures,mockApi} from './mock';

test('Home links edition coverage and publisher and topic shortcuts',async({page})=>{
  await mockApi(page);await page.goto('/');
  await expect(page.getByRole('heading',{name:'সর্বশেষ খবর'})).toBeVisible();
  await expect(page.getByRole('link',{name:'বিজ্ঞান',exact:true})).toHaveAttribute('href','/discover?category=science');
  await expect(page.getByRole('link',{name:'নমুনা প্রকাশক ক',exact:true})).toHaveAttribute('href','/newspapers/sample-a');
  await page.getByRole('link',{name:'আজকের সকালের সংবাদ'}).click();
  await expect(page.getByRole('heading',{name:'আজকের সকালের সংবাদ'})).toBeVisible();
  await expect(page.getByRole('link',{name:fixtures[1].title})).toBeVisible();
  await expect(page.getByRole('link',{name:fixtures[2].title})).toHaveCount(0);
});
