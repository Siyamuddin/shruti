import {ArrowUpRight, Headphones, Newspaper, Tags} from 'lucide-react';
import {Link} from 'react-router-dom';
import {useApi,type Article,type Category,type Collection,type Items,type Progress,type Source} from './api';
import {useAudio} from './audio';
import {Section,State} from './components';
import {numberLabel,useLanguage,usePreferences} from './i18n';
import {StoryGrid} from './stories';

export function ResumeShelf(){
  const {lang,t}=useLanguage();const track=useAudio(s=>s.track);
  const history=useApi<Collection<Progress>>('/progress?limit=5');
  const progress=history.data?.items.find(record=>!record.completed&&record.position_seconds>0&&record.article);
  if(!track&&!progress)return null;
  const href=track?(track.demo?`/player?sample=${encodeURIComponent(track.key.slice(5))}`:`/player?article=${track.articleId}`):`/player?article=${progress?.article_id}`;
  return <Section kicker={t('যেখানে থেমেছিলেন','WHERE YOU LEFT OFF')} title={t('শোনা চালিয়ে যান','Continue listening')}><Link className="sample-entry" to={href}><span className="sample-icon"><Headphones size={22}/></span><span><strong lang="bn">{track?.title??progress?.article?.title}</strong><small>{track?.demo?t('স্থানীয় ডেমো · সংবাদ নয়','Local demo · not news'):progress?`${numberLabel(Math.floor(progress.position_seconds),lang)} ${t('সেকেন্ড থেকে','seconds in')}`:t('সর্বশেষ শোনা','Last played')}</small></span><ArrowUpRight size={18}/></Link></Section>;
}
export function DiscoveryShelves(){
  const {lang,t}=useLanguage();const {prefs}=usePreferences();
  const categories=useApi<Items<Category>>('/categories');
  const sources=useApi<Collection<Source>>('/sources?limit=100');
  const saved=useApi<Collection<Article>>('/bookmarks?limit=3');
  const names=[...(categories.data?.items??[])].filter(c=>c.slug!=='latest').sort((a,b)=>Number(prefs.preferred_categories.includes(b.slug))-Number(prefs.preferred_categories.includes(a.slug)));
  const followed=prefs.preferred_sources??[];
  const publishers=[...(sources.data?.items??[])].sort((a,b)=>Number(followed.includes(b.slug))-Number(followed.includes(a.slug))||Number(b.enabled)-Number(a.enabled)).slice(0,5);
  return <>
    <Section kicker={t('নিজের পছন্দের খবর','QUICK LINKS')} title={t('বিষয় ধরে পড়ুন','Browse by topic')} link={{to:'/discover',label:t('সব বিষয়','All topics')}}>{categories.isError?<State kind="error" retry={()=>void categories.refetch()}/>:<div className="chip-row">{names.map(category=><Link className="chip topic-chip" key={category.slug} to={`/discover?category=${encodeURIComponent(category.slug)}`}><Tags size={14}/>{lang==='bn'?category.name_bn:category.name_en}</Link>)}</div>}</Section>
    <Section kicker={t('মূল প্রকাশকদের কাছে','AT THE SOURCE')} title={t('সংবাদপত্রের তাক','Publisher shelf')} link={{to:'/newspapers',label:t('সব সংবাদপত্র','All newspapers')}}>{sources.isError?<State kind="error" retry={()=>void sources.refetch()}/>:publishers.length?<div className="chip-row">{publishers.map(s=><Link className="chip topic-chip" key={s.slug} to={`/newspapers/${s.slug}`}><Newspaper size={15}/>{lang==='bn'?s.name_bn:s.name_en}</Link>)}</div>:<Link className="text-link" to="/newspapers">{t('প্রকাশকের তালিকা খুলুন','Browse publishers')}</Link>}</Section>
    {saved.data?.items.length?<Section kicker={t('আপনার সংগ্রহ','YOUR COLLECTION')} title={t('সম্প্রতি সংরক্ষিত','Recently saved')} link={{to:'/library',label:t('লাইব্রেরি','Library')}}><StoryGrid articles={saved.data.items}/></Section>:null}
  </>;
}
