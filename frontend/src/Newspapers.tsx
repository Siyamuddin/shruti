import {ArrowLeft,ArrowUpRight,Newspaper} from 'lucide-react';
import {useState} from 'react';
import {Link,useParams} from 'react-router-dom';
import {params,safeUrl,useApi,type Article,type Collection,type Source} from './api';
import {PageHeading,State} from './components';
import {dateLabel,numberLabel,useLanguage,usePreferences} from './i18n';
import {PublisherMark,StoryResults} from './stories';

export function useFollows(){
  const {prefs,change,query}=usePreferences();const followed=prefs.preferred_sources??[];
  function toggle(slug:string){change.mutate({preferred_sources:followed.includes(slug)?followed.filter(s=>s!==slug):[...followed,slug]});}
  return {followed,toggle,busy:query.isPending||query.isError||change.isPending,error:change.isError};
}
function SourceLabel({source}:{source:Source}){
  const {t}=useLanguage();
  return <span className={`badge ${source.enabled?'badge-active':''}`}><i/>{source.enabled?t('সক্রিয় ফিড','Active feed'):source.verification?.status==='verified'?t('ফিড বন্ধ','Feed disabled'):t('যাচাই হয়নি','Not verified')}</span>;
}
export default function Newspapers(){
  const {lang,t}=useLanguage(); const query=useApi<Collection<Source>>('/sources?limit=100'); const {followed,toggle,busy,error}=useFollows();
  return <><PageHeading kicker={t('প্রকাশকদের তালিকা','PUBLISHER DIRECTORY')} title={t('সংবাদপত্র','Newspapers')} description={t('বাংলাদেশের সংবাদপত্র, তাদের সাম্প্রতিক খবর ও মূল ওয়েবসাইট।','Explore Bangladeshi publishers, their latest stories, and original websites.')} icon={<Newspaper size={27}/>}/>
    {error&&<State kind="error" title={t('অনুসরণের পছন্দ সংরক্ষণ হয়নি','Could not save followed publishers')}/>}
    {query.isPending?<State kind="loading"/>:query.isError?<State kind="error" retry={()=>void query.refetch()}/>:!query.data.items.length?<State title={t('এখনো কোনো প্রকাশক নেই','No publishers yet')}/>:<div className="publisher-grid">{query.data.items.map(s=>{const href=safeUrl(s.website_url);return <article className="publisher" key={s.slug}><div className="publisher-top"><PublisherMark name={s.slug.slice(0,2).toUpperCase()}/><SourceLabel source={s}/></div><h2><Link to={`/newspapers/${s.slug}`}>{lang==='bn'?s.name_bn:s.name_en}</Link></h2><p>{numberLabel(s.article_count,lang)} {t('টি খবর','stories')} · {s.last_success_at?dateLabel(s.last_success_at,lang,true):t('এখনো আপডেট নেই','No updates yet')}</p><div className="publisher-actions"><button className="outline-button" disabled={busy} aria-pressed={followed.includes(s.slug)} onClick={()=>toggle(s.slug)}>{followed.includes(s.slug)?t('অনুসরণ করছেন','Following'):t('অনুসরণ করুন','Follow')}</button>{href&&<a className="icon-button" href={href} target="_blank" rel="noopener noreferrer" aria-label={t('প্রকাশকের ওয়েবসাইট','Publisher website')}><ArrowUpRight size={18}/></a>}</div></article>;})}</div>}
  </>;
}
export function NewspaperDetail(){
  const {lang,t}=useLanguage(); const {slug=''}=useParams(); const encoded=encodeURIComponent(slug);
  const query=useApi<Source>(`/sources/${encoded}`); const [offset,setOffset]=useState(0); const {followed,toggle,busy,error}=useFollows();
  const stories=useApi<Collection<Article>>(params(`/sources/${encoded}/articles`,{limit:12,offset:offset||undefined}),!!query.data);
  const source=query.data, href=safeUrl(source?.website_url);
  return <><Link className="text-link back-link" to="/newspapers"><ArrowLeft size={16}/>{t('সব সংবাদপত্র','All newspapers')}</Link>{query.isPending?<State kind="loading"/>:query.isError||!source?<State kind="error" retry={()=>void query.refetch()}/>:<>
    <PageHeading kicker={t('সংবাদপত্র','NEWSPAPER')} title={lang==='bn'?source.name_bn:source.name_en} description={`${numberLabel(source.article_count,lang)} ${t('টি খবর','stories')}`} icon={<Newspaper size={27}/>}/>
    <div className="publisher-actions detail-actions"><SourceLabel source={source}/><button className="outline-button" disabled={busy} aria-pressed={followed.includes(slug)} onClick={()=>toggle(slug)}>{followed.includes(slug)?t('অনুসরণ করছেন','Following'):t('অনুসরণ করুন','Follow')}</button>{href&&<a className="text-link" href={href} target="_blank" rel="noopener noreferrer">{t('প্রকাশকের ওয়েবসাইট','Publisher website')}<ArrowUpRight size={17}/></a>}</div>
    {error&&<State kind="error" title={t('অনুসরণের পছন্দ সংরক্ষণ হয়নি','Could not save followed publishers')}/>}
    <StoryResults query={stories} setOffset={setOffset}/>
  </>}</>;
}
