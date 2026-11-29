import {useState} from 'react';
import {useQueries,useQuery} from '@tanstack/react-query';
import {ArrowDown,ArrowUp,BookOpen,Headphones,Trash2} from 'lucide-react';
import {Link,useSearchParams} from 'react-router-dom';
import {api,params,useApi,type Article,type Collection,type Items,type LibraryQueue,type Progress,type Sample} from './api';
import {PageHeading,State} from './components';
import {dateLabel,numberLabel,useLanguage} from './i18n';
import {audioLabel,Paging,StoryGrid,useCollectionChange} from './stories';

export default function Library(){
  const {t}=useLanguage();const [search,setSearch]=useSearchParams();const tab=search.get('view')??'saved';
  const views=[['saved',t('সংরক্ষিত','Saved')],['queue',t('শোনার সারি','Queue')],['history',t('শোনার ইতিহাস','Listening history')],['samples',t('স্থানীয় অডিও','Local audio')]];
  return <><PageHeading kicker={t('আপনার সংগ্রহ','YOUR COLLECTION')} title={t('লাইব্রেরি','Library')} description={t('যা পড়বেন, যা শুনবেন, আর যেখানে থেমেছিলেন।','Pick up where you left off, or find a story you saved.')} icon={<BookOpen size={27}/>}/><nav className="chip-row library-nav" aria-label={t('লাইব্রেরির বিভাগ','Library sections')}>{views.map(([key,label])=><button key={key} className="chip" aria-pressed={tab===key} onClick={()=>setSearch(key==='saved'?{}:{view:key})}>{label}</button>)}</nav>
    {tab==='queue'?<QueueList/>:tab==='history'?<History/>:tab==='samples'?<LocalAudio/>:<Saved/>}
  </>;
}
function Saved(){
  const {t}=useLanguage();const [offset,setOffset]=useState(0);
  const query=useApi<Collection<Article>>(params('/bookmarks',{limit:12,offset:offset||undefined}));
  if(query.isPending)return <State kind="loading"/>;
  if(query.isError)return <State kind="error" retry={()=>void query.refetch()}/>;
  return query.data.items.length?<><StoryGrid articles={query.data.items}/><Paging result={query.data} setOffset={setOffset}/></>:<State title={t('কোনো খবর সংরক্ষণ করা হয়নি','No saved stories')}><Link className="text-link" to="/discover">{t('খবর খুঁজুন','Discover stories')}</Link>{offset>0&&<button className="text-link" onClick={()=>setOffset(0)}>{t('প্রথম পৃষ্ঠায় ফিরুন','Return to the first page')}</button>}</State>;
}
async function fetchQueue(signal:AbortSignal){
  const first=await api<Collection<LibraryQueue>>('/queue?limit=100','GET',undefined,signal);
  const items=[...first.items];
  while(items.length<first.total){ const page=await api<Collection<LibraryQueue>>(params('/queue',{limit:100,offset:items.length}),'GET',undefined,signal); if(!page.items.length)throw new Error('Queue changed during loading');items.push(...page.items); }
  if(new Set(items.map(x=>x.id)).size!==items.length)throw new Error('Queue changed during loading');
  return items.sort((a,b)=>a.sort_order-b.sort_order);
}
export function QueueList(){
  const {lang,t}=useLanguage(); const action=useCollectionChange();
  const q=useQuery({queryKey:['/queue','all'],queryFn:({signal})=>fetchQueue(signal)});
  const entries=q.data??[];
  const articles=useQueries({queries:entries.map(row=>({queryKey:[`/articles/${row.article_id}`],queryFn:({signal}:{signal:AbortSignal})=>api<Article>(`/articles/${row.article_id}`,'GET',undefined,signal),enabled:!row.article}))});
  function move(from:number,to:number){const ids=entries.map(e=>e.id);[ids[from],ids[to]]=[ids[to],ids[from]];action.mutate({path:'/queue',method:'PATCH',body:{item_ids:ids}});}
  if(q.isPending)return <State kind="loading"/>;
  if(q.isError)return <State kind="error" retry={()=>void q.refetch()}/>;
  if(!entries.length)return <State title={t('শোনার সারি খালি','Your queue is empty')}>{t('পরে শুনতে কোনো খবর সারিতে রাখুন।','Add stories to the queue for later.')}</State>;
  return <>{action.isError&&<State kind="error" title={t('সারি বদলায়নি','Queue was not changed')} retry={()=>void q.refetch()}/>}
    <p className="subtle-note">{t('অডিও না থাকলেও খবর সারিতে রাখা যায়।','You can queue stories even if audio isn’t available.')}</p><ol className="entry-list" aria-label={t('শোনার সারি','Listening queue')}>{entries.map((row,i)=>{const a=row.article??articles[i].data;return <li key={row.id}><span className="entry-number">{numberLabel(i+1,lang)}</span><div className="entry-text"><Link lang="bn" to={`/article/${row.article_id}`}>{a?.title??`${t('খবর','Story')} #${row.article_id}`}</Link>{a&&<small>{a.source_name_bn} · {audioLabel(a.audio_status,lang)}</small>}</div><div className="entry-actions"><button className="icon-button" aria-label={t('উপরে তুলুন','Move up')} disabled={action.isPending||i===0} onClick={()=>move(i,i-1)}><ArrowUp size={17}/></button><button className="icon-button" aria-label={t('নিচে নামান','Move down')} disabled={action.isPending||i===entries.length-1} onClick={()=>move(i,i+1)}><ArrowDown size={17}/></button><button className="icon-button" aria-label={t('সারি থেকে সরান','Remove from queue')} disabled={action.isPending} onClick={()=>action.mutate({path:`/queue/${row.id}`,method:'DELETE'})}><Trash2 size={17}/></button></div></li>;})}</ol></>;
}
function History(){
  const {lang,t}=useLanguage();const [offset,setOffset]=useState(0);const q=useApi<Collection<Progress>>(params('/progress',{limit:20,offset:offset||undefined}));
  const records=q.data?.items??[];
  const articles=useQueries({queries:records.map(row=>({queryKey:[`/articles/${row.article_id}`],queryFn:({signal}:{signal:AbortSignal})=>api<Article>(`/articles/${row.article_id}`,'GET',undefined,signal),enabled:!row.article}))});
  if(q.isPending)return <State kind="loading"/>;
  if(q.isError)return <State kind="error" retry={()=>void q.refetch()}/>;
  if(!records.length)return <State title={t('শোনার ইতিহাস নেই','No listening history')}>{t('সংবাদের অডিও শুনলে এখানে আপনার অবস্থান থাকবে।','Your place in an audio story will appear here.')}</State>;
  const groups=[{title:t('শোনা চালিয়ে যান','Continue listening'),completed:false},{title:t('শোনা শেষ','Completed'),completed:true}];
  return <>{groups.map(group=><section className="section" key={group.title}><h2 className="collection-title">{group.title}</h2>{records.some(p=>p.completed===group.completed)?<ul className="entry-list">{records.map((p,i)=>p.completed===group.completed?<li key={p.article_id}><Headphones size={20}/><div className="entry-text"><Link lang="bn" to={`/article/${p.article_id}`}>{p.article?.title??articles[i].data?.title??`${t('খবর','Story')} #${p.article_id}`}</Link><small>{dateLabel(p.updated_at,lang,true)} · {numberLabel(Math.floor(p.position_seconds),lang)} {t('সেকেন্ড','seconds')}</small></div>{!p.completed&&<Link className="outline-button" to={`/player?article=${p.article_id}`} state={{returnTo:'/library?view=history'}}>{t('শুনুন','Resume')}</Link>}</li>:null)}</ul>:<p className="subtle-note">{t('এই পৃষ্ঠায় কিছু নেই।','Nothing in this section on this page.')}</p>}</section>)}<Paging result={q.data} setOffset={setOffset}/></>;
}
function LocalAudio(){
  const {t}=useLanguage();const q=useApi<Items<Sample>>('/audio/samples');
  if(q.isPending)return <State kind="loading"/>;
  if(q.isError)return <State kind="error" retry={()=>void q.refetch()}/>;
  return q.data.items.length?<ul className="entry-list">{q.data.items.filter(s=>s.is_demo).map(s=><li key={s.id}><Headphones size={20}/><div className="entry-text"><strong lang="bn">{s.title}</strong><small>{s.id.endsWith('-narration')?t('নমুনা পাঠ · সংবাদ নয়','Sample narration · not news'):t('পরীক্ষামূলক সুর · সংবাদ বা কণ্ঠ নয়','Test tone · not news or narration')}</small></div><Link className="outline-button" to={`/player?sample=${encodeURIComponent(s.id)}`} state={{returnTo:'/library?view=samples'}}>{t('শুনুন','Listen')}</Link></li>)}</ul>:<State title={t('কোনো স্থানীয় অডিও নেই','No local audio')}/>;
}
