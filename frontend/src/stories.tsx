import {useEffect, useState} from 'react';
import {useMutation,useQueryClient} from '@tanstack/react-query';
import {ArrowDownRight, ArrowLeft, ArrowRight, Bookmark, CircleOff, Clock, Headphones, ListPlus, Newspaper} from 'lucide-react';
import {Link} from 'react-router-dom';
import {api, type Article, type AudioStatus, type Category, type Collection, type Items} from './api';
import {Signal,State} from './components';
import {clockLabel,dateLabel,numberLabel,useLanguage} from './i18n';

const labels:Record<string,[string,string]>={latest:['সর্বশেষ','Latest'],bangladesh:['বাংলাদেশ','Bangladesh'],politics:['রাজনীতি','Politics'],international:['আন্তর্জাতিক','International'],economy:['অর্থনীতি','Economy'],sports:['খেলাধুলা','Sports'],technology:['প্রযুক্তি','Technology'],entertainment:['বিনোদন','Entertainment'],health:['স্বাস্থ্য','Health'],education:['শিক্ষা','Education'],science:['বিজ্ঞান','Science'],opinion:['মতামত','Opinion']};
export function categoryName(slug:string,lang:string){ return labels[slug]?.[lang==='bn'?0:1] ?? slug; }
export function audioLabel(status:AudioStatus,lang:string) {
  const words:Record<AudioStatus,[string,string]>={unavailable:['অডিও নেই','No audio'],pending:['অপেক্ষায়','Audio pending'],generating:['তৈরি হচ্ছে','Preparing audio'],failed:['অডিও ব্যর্থ','Audio failed'],cancelled:['অডিও বাতিল','Audio cancelled'],ready:['অডিও আছে','Audio available']};
  return words[status]?.[lang==='bn'?0:1] ?? words.unavailable[lang==='bn'?0:1];
}
export function Art({category,wide=false}:{category:string;wide?:boolean}) {
  const index=Math.max(0,Object.keys(labels).indexOf(category));
  const {lang}=useLanguage();
  return <div className={`story-art art-${index%6} ${wide?'wide-art':''}`}>
    <Signal variant={index%6===3?'dusk':'neutral'}/><span className="art-tag">{categoryName(category,lang)}</span>
  </div>;
}
export function useCollectionChange() {
  const client=useQueryClient();
  return useMutation({mutationFn:({path,method,body}:{path:string;method:string;body?:unknown})=>api(path,method,body), onSuccess:()=>client.invalidateQueries({predicate:q=>/^\/(?:articles|bookmarks|queue|editions|search|sources\/[^/]+\/articles)(?:$|[/?])/.test(String(q.queryKey[0]))})});
}
export function BookmarkButton({article,expanded=false}:{article:Article;expanded?:boolean}) {
  const {t}=useLanguage(); const action=useCollectionChange(); const active=article.is_bookmarked;
  const name=active?t('সংরক্ষণ সরান','Remove bookmark'):t('সংরক্ষণ করুন','Bookmark');
  return <span className="inline-action"><button className={expanded?'outline-button':'icon-button'} type="button" aria-label={name} title={name} aria-pressed={active} disabled={action.isPending} onClick={()=>action.mutate(active?{path:`/bookmarks/${article.id}`,method:'DELETE'}:{path:'/bookmarks',method:'POST',body:{article_id:article.id}})}><Bookmark size={18} fill={active?'currentColor':'none'}/>{expanded&&name}</button>{action.isError&&<small role="alert">{t('সংরক্ষণ বদলায়নি','Bookmark not changed')}</small>}</span>;
}
export function QueueButton({article}:{article:Article}) {
  const {t}=useLanguage(); const action=useCollectionChange();
  return <span className="inline-action"><button className="outline-button" disabled={article.is_queued||action.isPending} onClick={()=>action.mutate({path:'/queue',method:'POST',body:{article_id:article.id}})}><ListPlus size={18}/>{article.is_queued?t('সারিতে আছে','In queue'):t('সারিতে রাখুন','Add to queue')}</button>{action.isError&&<small role="alert">{t('সারিতে যোগ হয়নি','Could not add to queue')}</small>}</span>;
}
export function StoryCard({article}:{article:Article}) {
  const {lang,t}=useLanguage();
  return <article className="story-card">
    <Art category={article.category}/><div className="story-content"><p className="story-meta"><span lang="bn">{article.source_name_bn}</span>{article.published_at&&<><span aria-hidden="true">·</span><time dateTime={article.published_at}>{dateLabel(article.published_at,lang,true)} · {clockLabel(article.published_at,lang)}</time></>}</p>
    <h3 lang="bn"><Link to={`/article/${article.id}`}>{article.title}</Link></h3>
    <div className="story-bottom"><span title={t('পড়ার আনুমানিক সময়','Estimated reading time')}><Clock size={14}/>{numberLabel(article.estimated_reading_minutes,lang)} {t('মিনিট','min')}</span><span>{article.audio_status==='ready'?<Headphones size={14}/>:<CircleOff size={14}/>} {audioLabel(article.audio_status,lang)}</span><BookmarkButton article={article}/></div></div>
  </article>;
}
export function StoryGrid({articles}:{articles:Article[]}) { return <div className="story-grid">{articles.map(a=><StoryCard key={a.id} article={a}/>)}</div>; }
export function CategoryChips({data,active,choose}:{data:Items<Category>|undefined;active:string;choose:(category:string)=>void}) {
  const {lang,t}=useLanguage();
  return <div className="chip-row" aria-label={t('খবরের বিষয়','Story categories')}>
    <button className="chip" aria-pressed={!active} onClick={()=>choose('')}>{t('সব বিষয়','All topics')}</button>
    {data?.items.filter(c=>c.slug!=='latest').map(c=><button className="chip" key={c.slug} aria-pressed={c.slug===active} onClick={()=>choose(c.slug)}>{lang==='bn'?c.name_bn:c.name_en}</button>)}
  </div>;
}
export function Paging({result,setOffset}:{result:Collection<unknown>;setOffset:(offset:number)=>void}) {
  const {t,lang}=useLanguage(); const {limit,offset,total}=result;
  if (total<=limit && offset===0) return null;
  return <nav className="paging" aria-label={t('ফলাফলের পৃষ্ঠা','Results pages')}><button className="outline-button" disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-limit))}><ArrowLeft size={16}/>{t('আগের পৃষ্ঠা','Previous')}</button><span>{numberLabel(offset+1,lang)}–{numberLabel(Math.min(offset+limit,total),lang)} / {numberLabel(total,lang)}</span><button className="outline-button" disabled={offset+limit>=total} onClick={()=>setOffset(offset+limit)}>{t('পরের পৃষ্ঠা','Next')}<ArrowRight size={16}/></button></nav>;
}
export function StoryResults({query,filtered,setOffset}:{query:{data:Collection<Article>|undefined;isPending:boolean;isError:boolean;refetch:()=>unknown};filtered?:boolean;setOffset:(n:number)=>void}) {
  const {t}=useLanguage();
  if(query.isPending)return <State kind="loading"/>;
  if(query.isError || !query.data)return <State kind="error" retry={()=>void query.refetch()}/>;
  if(!query.data.items.length)return <State title={filtered?t('এই ফিল্টারে কোনো খবর নেই','No stories match these filters'):undefined}>{filtered?t('অন্য শব্দ বা ফিল্টার দিয়ে আবার খুঁজুন।','Search again with different words or filters.'):t('যাচাই করা সংবাদসূত্র থেকে খবর এলে এখানে দেখা যাবে।','Stories appear as verified feeds supply them.')}</State>;
  return <><StoryGrid articles={query.data.items}/><Paging result={query.data} setOffset={setOffset}/></>;
}
export function PublisherMark({name}:{name:string}) {return <span className="publisher-mark" aria-hidden="true"><Newspaper size={22}/><small>{name}</small><ArrowDownRight size={12}/></span>;}
export function useDebounce(value:string,delay=220) {const [result,setResult]=useState(value);useEffect(()=>{const id=window.setTimeout(()=>setResult(value),delay);return ()=>clearTimeout(id);},[value,delay]);return result;}
