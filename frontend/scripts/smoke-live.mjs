import {strict as assert} from 'node:assert';
import {resolve} from 'node:path';
import {chromium, expect} from '@playwright/test';

const baseURL = 'http://127.0.0.1:8765';
const capture = process.argv.includes('--capture');
const browser = await chromium.launch({channel: 'chrome'});
const page = await browser.newPage({baseURL, viewport: {width: 1440, height: 1000}, colorScheme: 'light'});
const errors = [];
page.on('pageerror', error => errors.push(error.message));
async function get(path) {
  const response = await page.request.get(`/api/v1${path}`);
  assert(response.ok(), `${path} returned ${response.status()}`);
  return response.json();
}
async function screenshot(name) {
  if (!capture) return;
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({path: resolve('../docs/screenshots', name), animations: 'disabled'});
}
let article;
let createdBookmark = false;
let createdQueueId;
let result;
try {
  const status = await get('/system/status');
  assert.equal(status.backend.status, 'ok');
  assert.equal(status.database.status, 'ok');
  assert(status.scheduler.running, 'scheduler is not running');
  const active = status.sources.filter(s => s.enabled && s.health_status === 'healthy' && s.article_count > 0);
  assert(active.length >= 3, 'fewer than three healthy, populated news feeds');
  const {items: news} = await get('/articles?limit=6');
  const [saved, queued, editions, {items: samples}] = await Promise.all([
    get('/bookmarks?limit=100'), get('/queue?limit=100'), get('/editions/today'), get('/audio/samples'),
  ]);
  assert(editions.morning?.articles?.length || editions.evening?.articles?.length, 'no current Dhaka edition has stories');
  assert(samples.length > 0 && samples[0].is_demo, 'the app must have a labeled demo track');
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('lang', 'bn');
  await expect(page.getByRole('link', {name: news[0].title, exact: true}).first()).toBeVisible();
  await screenshot('09-live-home-desktop.png');
  assert.equal(saved.items.length, saved.total, 'bookmark collection must fit on one page for this check');
  assert.equal(queued.items.length, queued.total, 'queue collection must fit on one page for this check');
  const blockedIds = new Set([...saved.items.map(s => s.id), ...queued.items.map(s => s.article_id)]);
  const usable = news.find(item => !blockedIds.has(item.id));
  assert(usable, 'need a fresh top story not already bookmarked or queued');
  article = usable;
  const term = article.title.split(/\s+/u).find(word => /^[\u0980-\u09ff]{4,}$/u.test(word));
  assert(term, 'no Bengali search term in the selected headline');
  await page.goto('/discover');
  await page.getByRole('searchbox').fill(term);
  await expect(page.getByRole('link', {name: article.title, exact: true}).first()).toBeVisible();
  await page.goto(`/article/${article.id}`);
  await expect(page.getByRole('heading', {name: article.title, exact: true})).toBeVisible();
  await expect(page.getByRole('link', {name: 'মূল সংবাদ পড়ুন'})).toHaveAttribute('href', article.canonical_url);
  await expect(page.getByRole('button', {name: 'অডিও নেই'})).toBeDisabled();
  const [bookmark] = await Promise.all([
    page.waitForResponse(r => r.url() === `${baseURL}/api/v1/bookmarks` && r.request().method() === 'POST'),
    page.getByRole('button', {name: 'সংরক্ষণ করুন'}).click(),
  ]);
  assert.equal(bookmark.status(), 201, 'the browser must create a new bookmark');
  createdBookmark = true;
  await expect(page.getByRole('button', {name: 'সংরক্ষণ সরান'})).toBeVisible();
  const [queueEntry] = await Promise.all([
    page.waitForResponse(r => r.url() === `${baseURL}/api/v1/queue` && r.request().method() === 'POST'),
    page.getByRole('button', {name: 'সারিতে রাখুন'}).click(),
  ]);
  assert.equal(queueEntry.status(), 201, 'the browser must create a new queue entry');
  createdQueueId = (await queueEntry.json()).id;
  assert(Number.isInteger(createdQueueId), 'queue response needs an item ID');
  await expect(page.getByRole('button', {name: 'সারিতে আছে'})).toBeDisabled();
  await page.goto('/library');
  await expect(page.getByRole('link', {name: article.title, exact: true})).toBeVisible();
  await page.goto('/library?view=queue');
  await expect(page.getByRole('list', {name: 'শোনার সারি'})).toContainText(article.title);
  await page.goto('/player');
  await expect(page.getByText('পরীক্ষামূলক সুর · সংবাদ বা কণ্ঠ নয়', {exact: true}).first()).toBeVisible();
  await page.getByRole('button', {name: 'চালান', exact: true}).click();
  const audio = page.locator('audio');
  await expect.poll(() => audio.evaluate(el => el.currentTime)).toBeGreaterThan(0);
  await page.getByRole('button', {name: '১৫ সেকেন্ড সামনে'}).click();
  await expect.poll(() => audio.evaluate(el => el.currentTime)).toBeGreaterThan(14);
  await page.getByLabel('শোনার গতি').selectOption('1.5');
  await expect.poll(() => audio.evaluate(el => el.playbackRate)).toBe(1.5);
  await page.setViewportSize({width: 390, height: 844});
  await page.getByRole('link', {name: 'প্লেয়ার ছোট করুন'}).click();
  await expect(page.getByRole('region', {name: 'মিনি প্লেয়ার'})).toBeVisible();
  await expect(audio).toHaveCount(1);
  await expect.poll(() => audio.evaluate(el => el.currentTime)).toBeGreaterThan(14);
  await page.getByRole('region', {name: 'মিনি প্লেয়ার'}).getByRole('button', {name: 'বিরতি'}).click();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  await screenshot('10-live-home-mobile.png');
  assert.deepEqual(errors, [], 'uncaught page exceptions');
  result = {passed: true, headlines: status.counts.articles,
    active: active.map(s => [s.name_en, s.article_count]), demo_tracks: samples.length};
} finally {
  try {
    // Restore only records for this fresh article; leave all prior profile data alone.
    if (createdBookmark) {
      assert((await page.request.delete(`/api/v1/bookmarks/${article.id}`)).ok(), 'could not clean up QA bookmark');
      assert(!(await get('/bookmarks?limit=100')).items.some(item => item.id === article.id), 'QA bookmark still exists');
    }
    if (createdQueueId !== undefined) {
      assert((await page.request.delete(`/api/v1/queue/${createdQueueId}`)).ok(), 'could not clean up QA queue item');
      assert(!(await get('/queue?limit=100')).items.some(item => item.id === createdQueueId), 'QA queue item still exists');
    }
  } finally { await browser.close(); }
}
console.log(JSON.stringify(result, null, 2));
