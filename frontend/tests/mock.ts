import type { Page, Route } from '@playwright/test';
import type { Article, Prefs, LibraryQueue, Progress } from '../src/api';
export const pageOf = <T>(items: T[], limit = 20, offset = 0) => ({ items: items.slice(offset, offset + limit), total: items.length, limit, offset });
export const fixtures:Article[] = ['বাংলা অক্ষরের নমুনা','বেতার তরঙ্গের নমুনা','সবুজ রেখার নমুনা'].map((title,i)=>({id:i+1,title,excerpt:'এটি কেবল ইন্টারফেস পরীক্ষার জন্য লেখা একটি অংশ। এটি প্রকাশিত সংবাদ নয়।', permitted_body:null, canonical_url:`https://example.com/demo/${i+1}`,author:null,image_url:null,category:['science','technology','bangladesh'][i],published_at:`2026-08-02T0${2-i}:00:00Z`,fetched_at:'2026-08-02T02:12:00Z',estimated_reading_minutes:2,content_permission:'headline_excerpt',source_slug:i===2?'sample-b':'sample-a',source_name_bn:i===2?'নমুনা প্রকাশক খ':'নমুনা প্রকাশক ক',audio_status:'unavailable',is_bookmarked:false,is_queued:false}));
const categories=[{slug:'science',name_bn:'বিজ্ঞান',name_en:'Science'},{slug:'technology',name_bn:'প্রযুক্তি',name_en:'Technology'},{slug:'bangladesh',name_bn:'বাংলাদেশ',name_en:'Bangladesh'}];
const sources=[['a','ক'],['b','খ'],['c','গ']].map(([id,bn],i)=>({slug:`sample-${id}`, name_bn:`নমুনা প্রকাশক ${bn}`,name_en:`Sample publisher ${id.toUpperCase()}`, website_url:'https://example.com/',enabled:i<2,article_count:i===0?2:i===1?1:0,last_success_at:i<2?'2026-08-02T02:12:00Z':null,verification:{status:i<2?'verified':'unverified'}}));

export async function mockApi(page: Page, options: { empty?: boolean; fail?: boolean; audio?: boolean } = {}) {
  await page.clock.setFixedTime(new Date('2026-08-02T02:30:00Z'));
  const saved=new Set<number>();
  const queue:LibraryQueue[]=[];
  const progress:Progress[]=[];
  let prefs:Prefs={language:'bn',theme:'system',font_size:20,playback_speed:1,preferred_voice:null,preferred_categories:[]};
  const all=options.empty?[]:fixtures;
  const article=(id:number)=>{const a=all.find(f=>f.id===id);return a&&{...a,is_bookmarked:saved.has(id),is_queued:queue.some(q=>q.article_id===id)};};
  let seq=0;
  await page.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.slice('/api/v1'.length);
    const method=route.request().method();
    const param=(key:string)=>url.searchParams.get(key) ?? '';
    const paged=<T>(items:T[])=>pageOf(items,Number(param('limit')||20),Number(param('offset')||0));
    const reply=(json:unknown,status=200)=>route.fulfill({status,json});
    if (options.fail && path === '/articles') return reply({ error: { message: 'Offline test', code: 'offline', details: null } },503);
    if (path === '/editions/today') return reply({ edition_date:'2026-08-02', morning:all.length?{id:1,edition_date:'2026-08-02',edition_type:'morning',title:'আজকের সকালের সংবাদ',articles:all.slice(0,2).map(a=>article(a.id))}:null, evening:null });
    if (path === '/preferences') { if(method==='PUT') prefs={...prefs,...route.request().postDataJSON()}; return reply(prefs); }
    if (path === '/categories') return reply({items:categories});
    if (path === '/sources') return reply(paged(sources));
    if (/^\/sources\/[^/]+$/.test(path)) return reply(sources.find(s=>s.slug===path.split('/')[2]));
    if (/^\/articles\/\d+$/.test(path)) return reply(article(Number(path.split('/')[2]))??{error:{message:'Not found'}},article(Number(path.split('/')[2]))?200:404);
    if (path === '/articles' || path === '/search' || /^\/sources\/[^/]+\/articles$/.test(path)) {
      const src=param('source_slug')||(/^\/sources/.test(path)?path.split('/')[2]:'');
      const result=all.filter(a=>(!src||a.source_slug===src)&&(!param('category')||a.category===param('category'))&&(!param('date_from')||a.published_at!.slice(0,10)>=param('date_from'))&&(!param('date_to')||a.published_at!.slice(0,10)<=param('date_to'))&&(!param('q')||`${a.title} ${a.excerpt} ${a.source_name_bn} ${sources.find(s=>s.slug===a.source_slug)?.name_en}`.toLowerCase().includes(param('q').toLowerCase())));
      return reply(paged(result.map(a=>article(a.id))));
    }
    if (path === '/bookmarks' && method==='POST') {saved.add(route.request().postDataJSON().article_id);return reply({ok:true});}
    if (path.startsWith('/bookmarks/')&&method==='DELETE') {saved.delete(Number(path.split('/')[2]));return route.fulfill({status:204});}
    if (path === '/bookmarks') return reply(paged([...saved].map(article)));
    if (path === '/queue' && method==='POST') {const {article_id}=route.request().postDataJSON();queue.push({article_id,id:++seq,sort_order:queue.length,added_at:new Date().toISOString()});return reply(queue.at(-1));}
    if (path === '/queue' && method==='PATCH') {const {item_ids}=route.request().postDataJSON() as {item_ids:number[]}; if(item_ids.length!==queue.length||new Set(item_ids).size!==queue.length||item_ids.some(id=>!queue.some(q=>q.id===id)))return reply({},422);const order=item_ids.map((id,i)=>({...queue.find(q=>q.id===id)!,sort_order:i}));queue.splice(0,queue.length,...order);}
    if (path.startsWith('/queue/')&&method==='DELETE') {const i=queue.findIndex(q=>q.id===Number(path.split('/')[2]));if(i>=0)queue.splice(i,1);return route.fulfill({status:204});}
    if (path === '/queue') return reply(paged(queue.map(q=>({...q,article:article(q.article_id)}))));
    if (path === '/progress' && method==='DELETE') {progress.length=0;return route.fulfill({status:204});}
    if (path === '/progress') return reply(paged(progress.map(p=>({...p,article:article(p.article_id)}))));
    if (path.startsWith('/progress/')&&method==='PUT') {const article_id=Number(path.split('/')[2]);const item={article_id,updated_at:new Date().toISOString(),...route.request().postDataJSON()};const i=progress.findIndex(p=>p.article_id===article_id);if(i>=0)progress[i]=item;else progress.push(item);return reply(item);}
    if (path === '/audio/samples') return reply({items:options.audio ? ['alpha','beta'].map((id,i)=>({id,title:i?'ছন্দের নমুনা':'পরীক্ষামূলক সুর',description:'কৃত্রিম সুর; এটি কণ্ঠ বা সংবাদ নয়।',duration_seconds:40,audio_url:`/api/v1/audio/samples/${id}/file`,is_demo:true,paragraphs:['এটি একটি পাঠের নমুনা।','দ্বিতীয় অনুচ্ছেদ।'],paragraph_timings:[{paragraph_index:0,start_seconds:0,end_seconds:10},{paragraph_index:1,start_seconds:10,end_seconds:40}]})):[]});
    if (path.endsWith('/file')&&path.startsWith('/audio/samples/')) return serveTone(route);
    if (path === '/audio/1' && options.audio) return reply({status:'ready',id:22,audio_url:'/api/v1/audio/1/file',duration_seconds:40,voice_id:null,is_demo:false});
    if (path === '/audio/1/file' && options.audio) return serveTone(route);
    if (path.startsWith('/audio/')) return reply({status:'unavailable'});
    if (path === '/system/status') return reply({status:'ok',database:'ok',scheduler_enabled:false,refresh_running:false,article_count:all.length,audio_count:0,storage_bytes:4096,database_bytes:4096,audio_bytes:0,sources,recent_errors:[]});
    if (path === '/system/refresh') return reply({status:'accepted',accepted:true,refresh_running:true},202);
    return reply(paged([]));
  });
}
let wav:Buffer|undefined;
function serveTone(route:Route){
  const body=wav??=tone();const range=route.request().headers().range;
  const match=range?.match(/^bytes=(\d+)-(\d*)$/);
  if(!match)return route.fulfill({contentType:'audio/wav',headers:{'accept-ranges':'bytes'},body});
  const start=Number(match[1]),end=match[2]?Math.min(Number(match[2]),body.length-1):body.length-1;
  if(start>end)return route.fulfill({status:416,headers:{'content-range':`bytes */${body.length}`}});
  return route.fulfill({status:206,contentType:'audio/wav',headers:{'accept-ranges':'bytes','content-range':`bytes ${start}-${end}/${body.length}`,'content-length':String(end-start+1)},body:body.subarray(start,end+1)});
}
function tone(){
  const rate=8000, length=rate*40, buffer=Buffer.alloc(44+length*2);
  buffer.write('RIFF');buffer.writeUInt32LE(buffer.length-8,4);buffer.write('WAVEfmt ',8);buffer.writeUInt32LE(16,16);
  buffer.writeUInt16LE(1,20);buffer.writeUInt16LE(1,22);buffer.writeUInt32LE(rate,24);buffer.writeUInt32LE(rate*2,28);
  buffer.writeUInt16LE(2,32);buffer.writeUInt16LE(16,34);buffer.write('data',36);buffer.writeUInt32LE(length*2,40);
  for(let i=0;i<length;i++) buffer.writeInt16LE(Math.round(400*Math.sin(i*2*Math.PI*220/rate)),44+i*2);
  return buffer;
}
