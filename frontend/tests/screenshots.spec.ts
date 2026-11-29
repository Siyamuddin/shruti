import {expect,test,type Page} from '@playwright/test';
import {resolve} from 'node:path';
import {fixtures,mockApi} from './mock';

async function shot(page:Page,filename:string){
  await page.evaluate(()=>document.fonts.ready);
  expect(await page.evaluate(()=>[...document.fonts].some(f=>f.status==='loaded'&&f.family.includes('Noto Serif Bengali')))).toBe(true);
  if(process.env.SHRUTI_CAPTURE==='1')await page.screenshot({path:resolve('../docs/screenshots',`${filename}.png`),fullPage:!['02-home-mobile','08-dark-home'].includes(filename),animations:'disabled'});
}
test('Desktop reference screens fit and render with local fonts',async({page})=>{
  await mockApi(page,{audio:true});
  await page.goto('/');await expect(page.getByRole('heading',{name:'শুভ সকাল'})).toBeVisible();
  await expect(page.getByRole('link',{name:fixtures[0].title}).first()).toBeVisible();await shot(page,'01-home-desktop');
  const coverage=[['/discover','খবর খুঁজুন','03-discover'],['/newspapers','সংবাদপত্র','04-newspapers'],['/article/1',fixtures[0].title,'05-article-reader'],['/player','পরীক্ষামূলক সুর','06-full-player']];
  for(const [url,name,id] of coverage){await page.goto(url);await expect(page.getByRole('heading',{name,exact:true})).toBeVisible();await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth)).toBe(1440);await shot(page,id);}
  await page.goto('/article/1');await page.getByRole('button',{name:'সংরক্ষণ করুন'}).click();await expect(page.getByRole('button',{name:'সংরক্ষণ সরান'})).toBeVisible();
  await page.goto('/library');await expect(page.getByRole('link',{name:fixtures[0].title})).toBeVisible();await shot(page,'07-library');
  await page.goto('/settings');await page.getByLabel('থিম',{exact:true}).selectOption('dark');await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
  await page.goto('/');await expect(page.locator('html')).toHaveAttribute('data-theme','dark');await shot(page,'08-dark-home');
});
test('Mobile and tablet navigation stays within viewport with a persistent mini player',async({page})=>{
  await mockApi(page,{audio:true});await page.setViewportSize({width:390,height:844});
  await page.goto('/player');await expect(page.getByRole('heading',{name:'পরীক্ষামূলক সুর'})).toBeVisible();
  await page.getByRole('link',{name:'প্লেয়ার ছোট করুন'}).click();await expect(page.getByRole('region',{name:'মিনি প্লেয়ার'})).toBeVisible();
  await expect(page.getByRole('link',{name:fixtures[0].title}).first()).toBeVisible();await shot(page,'02-home-mobile');
  for(const width of [375,390,768,1280]){
    await page.setViewportSize({width,height:844});
    await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth)).toBe(width);
  }
});
