import {expect,test} from '@playwright/test';
import {fixtures,mockApi} from './mock';

test('A labeled demo tone plays, seeks, changes rate, and survives client-side routing',async({page})=>{
  await mockApi(page,{audio:true});await page.goto('/player');
  await expect(page.getByRole('heading',{name:'পরীক্ষামূলক সুর',exact:true})).toBeVisible();
  await expect(page.getByText('পরীক্ষামূলক সুর · সংবাদ বা কণ্ঠ নয়',{exact:true}).first()).toBeVisible();
  await page.getByRole('button',{name:'চালান',exact:true}).click();
  const audio=page.locator('audio'); await expect(audio).toHaveCount(1);
  await expect.poll(()=>audio.evaluate(a=>(a as HTMLAudioElement).currentTime)).toBeGreaterThan(0);
  await page.getByRole('button',{name:'১৫ সেকেন্ড সামনে'}).click();
  await expect.poll(()=>audio.evaluate(a=>(a as HTMLAudioElement).currentTime)).toBeGreaterThan(14);
  await expect(page.locator('[data-active-paragraph="true"]')).toContainText('দ্বিতীয় অনুচ্ছেদ');
  await page.getByLabel('শোনার গতি').selectOption('1.5');
  await expect.poll(()=>audio.evaluate(a=>(a as HTMLAudioElement).playbackRate)).toBe(1.5);
  await page.getByRole('link',{name:'প্লেয়ার ছোট করুন'}).click();
  const mini=page.getByRole('region',{name:'মিনি প্লেয়ার'});
  await expect(mini).toBeVisible(); await expect(audio).toHaveCount(1);
  await expect.poll(()=>audio.evaluate(a=>(a as HTMLAudioElement).currentTime)).toBeGreaterThan(14);
  await mini.getByRole('button',{name:'বিরতি'}).click();
  await expect.poll(()=>audio.evaluate(a=>(a as HTMLAudioElement).paused)).toBe(true);
  await page.reload(); await expect(page.getByRole('region',{name:'মিনি প্লেয়ার'})).toBeVisible();
  await expect.poll(()=>audio.evaluate(a=>(a as HTMLAudioElement).currentTime)).toBeGreaterThan(14);
});

test('Demo transport selects the next and previous sample',async({page})=>{
  await mockApi(page,{audio:true});await page.goto('/player');
  await expect(page.getByRole('heading',{name:'পরীক্ষামূলক সুর'})).toBeVisible();
  await page.getByRole('button',{name:'পরের অডিও'}).click();
  await expect(page.getByRole('heading',{name:'ছন্দের নমুনা'})).toBeVisible();
  await expect(page.getByRole('button',{name:'পরের অডিও'})).toBeDisabled();
  await page.getByRole('button',{name:'আগের অডিও'}).click();
  await expect(page.getByRole('heading',{name:'পরীক্ষামূলক সুর'})).toBeVisible();
});

test('A demo ending advances the sample after the player is minimized',async({page})=>{
  await mockApi(page,{audio:true});await page.goto('/player');
  await page.getByRole('button',{name:'চালান',exact:true}).click();
  const audio=page.locator('audio');
  await expect.poll(()=>audio.evaluate(a=>(a as HTMLAudioElement).currentTime)).toBeGreaterThan(0);
  await page.getByRole('link',{name:'প্লেয়ার ছোট করুন'}).click();
  await audio.evaluate(a=>{const el=a as HTMLAudioElement;el.currentTime=el.duration-.15;});
  const mini=page.getByRole('region',{name:'মিনি প্লেয়ার'});
  await expect(mini).toContainText('ছন্দের নমুনা');
  await expect.poll(()=>audio.evaluate(a=>(a as HTMLAudioElement).paused)).toBe(false);
});

test('Authorized article progress is written and offered in history',async({page})=>{
  await mockApi(page,{audio:true}); await page.goto('/player?article=1');
  await expect(page.getByRole('heading',{name:fixtures[0].title})).toBeVisible();
  await page.getByRole('button',{name:'চালান',exact:true}).click();
  await expect.poll(()=>page.locator('audio').evaluate(a=>(a as HTMLAudioElement).currentTime)).toBeGreaterThan(0);
  await page.getByRole('button',{name:'১৫ সেকেন্ড সামনে'}).click();
  const saved=page.waitForResponse(r=>r.url().endsWith('/api/v1/progress/1')&&r.request().method()==='PUT'&&r.request().postDataJSON().position_seconds>14);
  await page.getByRole('button',{name:'বিরতি',exact:true}).click(); await saved;
  await page.goto('/library?view=history');
  await expect(page.getByRole('heading',{name:'শোনা চালিয়ে যান'})).toBeVisible();
  await expect(page.getByRole('link',{name:fixtures[0].title,exact:true})).toBeVisible();
  await page.goto('/settings');await page.getByRole('button',{name:'শোনার ইতিহাস পরিষ্কার করুন'}).click();
  await page.getByRole('button',{name:'ইতিহাস মুছুন',exact:true}).click();
  await expect(page.getByText('শোনার ইতিহাস মুছে ফেলা হয়েছে।')).toBeVisible();
  await page.goto('/library?view=history');await expect(page.getByText('শোনার ইতিহাস নেই')).toBeVisible();
});
