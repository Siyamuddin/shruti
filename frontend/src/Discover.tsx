import {Compass,Search} from 'lucide-react';
import {useRef} from 'react';
import {useSearchParams} from 'react-router-dom';
import {params,useApi,type Article,type Category,type Collection,type Items,type Source} from './api';
import {PageHeading,State} from './components';
import {useLanguage} from './i18n';
import {CategoryChips,StoryResults,useDebounce} from './stories';

export default function Discover(){
  const {t,lang}=useLanguage();
  const [filters,setFilters]=useSearchParams();
  const committed=filters.toString();
  const pending=useRef({committed,filters});
  if(pending.current.committed!==committed) pending.current={committed,filters};
  const get=(key:string)=>filters.get(key)??'';
  function update(key:string,value:string,replace=false){
    // Router search updates are not queued like functional React state updates.
    // Merge quick successive edits even before the new URL renders.
    const next=new URLSearchParams(pending.current.filters);
    if(key!=='offset')next.delete('offset');
    if(value)next.set(key,value);else next.delete(key);
    pending.current.filters=next;
    setFilters(next,{replace});
  }
  function clear(){const next=new URLSearchParams();pending.current.filters=next;setFilters(next);}
  const typed=get('q'); const q=useDebounce(typed.normalize('NFC').trim());
  const category=get('category'),source_slug=get('source_slug'),date_from=get('date_from'),date_to=get('date_to');
  const offset=Math.max(0,Number.parseInt(get('offset'),10)||0);
  const filtered=Boolean(q||category||source_slug||date_from||date_to);
  const useSearch=Boolean(q&&!category&&!source_slug&&!date_from&&!date_to);
  const datesValid=!date_from||!date_to||date_from<=date_to;
  const categories=useApi<Items<Category>>('/categories');
  const sources=useApi<Collection<Source>>('/sources?limit=100');
  const news=useApi<Collection<Article>>(params(useSearch?'/search':'/articles',{q,category,source_slug,date_from,date_to,offset:offset||undefined,limit:12}),datesValid);
  return <>
    <PageHeading kicker={t('সংবাদ ডেস্ক','NEWS DESK')} title={t('খবর খুঁজুন','Discover')} description={t('বিষয়, প্রকাশক বা সময় ধরে খুঁজে নিন।','Find stories by topic, publisher, or date.')} icon={<Compass size={27}/>}/>
    <div className="filters">
      <label className="search-field"><Search size={22}/><span className="sr-only">{t('খবর খুঁজুন','Search stories')}</span><input type="search" placeholder={t('শিরোনাম, প্রকাশক বা বিষয়…','Headline, publisher or topic…')} value={typed} onChange={e=>update('q',e.currentTarget.value,true)}/></label>
      <CategoryChips data={categories.data} active={category} choose={v=>update('category',v)}/>
      <div className="filter-row">
        <label>{t('প্রকাশক','Publisher')}<select aria-label={t('প্রকাশক','Publisher')} value={source_slug} onChange={e=>update('source_slug',e.currentTarget.value)}><option value="">{t('সব প্রকাশক','All publishers')}</option>{sources.data?.items.map(s=><option value={s.slug} key={s.slug}>{lang==='bn'?s.name_bn:s.name_en}</option>)}</select></label>
        <label>{t('প্রকাশের শুরু','Published from')}<input type="date" value={date_from} onChange={e=>update('date_from',e.currentTarget.value)}/></label>
        <label>{t('প্রকাশের শেষ','Published to')}<input type="date" value={date_to} onChange={e=>update('date_to',e.currentTarget.value)}/></label>
        {filters.size>0&&<button className="text-link" onClick={clear}>{t('ফিল্টার মুছুন','Clear filters')}</button>}
      </div>
    </div>
    <div className="result-header"><h2>{filtered?t('খোঁজের ফল','Search results'):t('সর্বশেষ খবর','Latest stories')}</h2><p className="eyebrow">{t('প্রকাশের সময় অনুযায়ী','By publication time')}</p></div>
    {!datesValid?<State kind="error" title={t('শেষের তারিখ শুরুর তারিখের আগে','The end date precedes the start date')}/>:<StoryResults query={news} filtered={filtered} setOffset={n=>update('offset',n?String(n):'')}/>}
  </>;
}
