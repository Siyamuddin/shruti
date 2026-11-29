import {AudioLines,ArrowUpRight,Database,Globe2,Palette,Settings as Gear,SlidersHorizontal} from 'lucide-react';
import {Link} from 'react-router-dom';
import {useMutation,useQueryClient} from '@tanstack/react-query';
import {api,speeds,useApi,type Category,type Items} from './api';
import {clearLocalProgress,setRate} from './audio';
import {PageHeading,State} from './components';
import {numberLabel,useLanguage,usePreferences} from './i18n';
import {useState} from 'react';

export default function Settings(){
  const {lang,t}=useLanguage();const {prefs,change,query}=usePreferences();const [confirmClear,setConfirmClear]=useState(false);
  const client=useQueryClient();
  const clear=useMutation({mutationFn:async()=>{await clearLocalProgress();await api('/progress','DELETE');},onSuccess:async()=>{setConfirmClear(false);await client.invalidateQueries({predicate:q=>String(q.queryKey[0]).startsWith('/progress')});}});
  const categories=useApi<Items<Category>>('/categories');
  const disabled=query.isPending||query.isError||change.isPending;
  const label={lang:t('ভাষা','Language'),theme:t('থিম','Theme'),font:t('পড়ার অক্ষরের আকার','Reading text size'),speed:t('শোনার ডিফল্ট গতি','Default playback speed')};
  return <><PageHeading kicker={t('আপনার শ্রুতি','MAKE IT YOURS')} title={t('সেটিংস','Settings')} description={t('পড়া ও শোনার অভিজ্ঞতা নিজের মতো করে নিন।','Make Shruti feel right for reading and listening.')} icon={<Gear size={27}/>}/>
    {query.isError&&<State kind="error" retry={()=>void query.refetch()}/>}{change.isError&&<State kind="error" title={t('পছন্দ সংরক্ষণ হয়নি','Preferences were not saved')}/>}
    <div className="settings-grid">
      <section className="settings-card"><h2><Palette size={23}/>{t('পড়ার অভিজ্ঞতা','Reading')}</h2>
        <label className="setting-input">{label.lang}<select aria-label={label.lang} disabled={disabled} value={prefs.language} onChange={e=>change.mutate({language:e.currentTarget.value==='en'?'en':'bn'})}><option value="bn">বাংলা</option><option value="en">English</option></select></label>
        <label className="setting-input">{label.theme}<select aria-label={label.theme} disabled={disabled} value={prefs.theme} onChange={e=>change.mutate({theme:e.currentTarget.value as typeof prefs.theme})}><option value="system">{t('সিস্টেম অনুযায়ী','System')}</option><option value="light">{t('হালকা','Light')}</option><option value="dark">{t('গাঢ়','Dark')}</option></select></label>
        <label className="setting-input">{label.font}<select aria-label={label.font} value={prefs.font_size} disabled={disabled} onChange={e=>change.mutate({font_size:Number(e.currentTarget.value)})}>{Array.from(new Set([...Array.from({length:12},(_,i)=>14+i*2),prefs.font_size])).sort((a,b)=>a-b).map(n=><option key={n} value={n}>{numberLabel(n,lang)} px</option>)}</select></label>
      </section>
      <section className="settings-card"><h2><AudioLines size={23}/>{t('শোনার অভিজ্ঞতা','Listening')}</h2>
        <label className="setting-input">{label.speed}<select aria-label={label.speed} value={prefs.playback_speed} disabled={disabled} onChange={e=>change.mutate({playback_speed:Number(e.currentTarget.value)},{onSuccess:p=>setRate(p.playback_speed)})}>{speeds.map(s=><option value={s} key={s}>{numberLabel(s,lang)}×</option>)}</select></label>
        <Link className="settings-link" to="/voices">{t('পরিকল্পিত কণ্ঠ','Planned voices')}<ArrowUpRight size={17}/></Link>
        <Link className="settings-link" to="/player" state={{returnTo:'/settings'}}>{t('ডেমো প্লেয়ার','Demo player')}<ArrowUpRight size={17}/></Link>
      </section>
      <section className="settings-card"><h2><Globe2 size={23}/>{t('খবরের পছন্দ','News preferences')}</h2><p className="subtle-note">{t('পছন্দের বিষয়গুলো হোমে সহজে খুঁজে পাবেন।','Your preferred topics appear first on Home.')}</p><div className="chip-row">{categories.data?.items.filter(c=>c.slug!=='latest').map(c=>{const active=prefs.preferred_categories.includes(c.slug);return <button key={c.slug} className="chip" aria-pressed={active} disabled={disabled} onClick={()=>change.mutate({preferred_categories:active?prefs.preferred_categories.filter(x=>x!==c.slug):[...prefs.preferred_categories,c.slug]})}>{lang==='bn'?c.name_bn:c.name_en}</button>;})}</div><Link className="settings-link" to="/newspapers">{t('প্রকাশক অনুসরণ করুন','Follow publishers')}<ArrowUpRight size={17}/></Link></section>
      <section className="settings-card"><h2><Database size={23}/>{t('স্থানীয় তথ্য','Local data')}</h2><label className="checkbox-row"><input type="checkbox" disabled={disabled} checked={prefs.auto_refresh??true} onChange={e=>change.mutate({auto_refresh:e.currentTarget.checked})}/>{t('স্বয়ংক্রিয় হালনাগাদ','Automatic refresh')}</label>
        <label className="setting-input">{t('অডিও ক্যাশ সীমা','Audio cache limit')}<select aria-label={t('অডিও ক্যাশ সীমা','Audio cache limit')} disabled={disabled} value={prefs.audio_cache_limit_mb??500} onChange={e=>change.mutate({audio_cache_limit_mb:Number(e.currentTarget.value)})}>{[...new Set([100,250,500,1000,2000,prefs.audio_cache_limit_mb??500])].sort((a,b)=>a-b).map(n=><option key={n} value={n}>{numberLabel(n,lang)} MB</option>)}</select></label>
        {confirmClear?<div className="confirm-clear"><p>{t('সংবাদের ইতিহাস ও স্থানীয় ডেমোর অবস্থান মুছে যাবে।','Story history and local demo positions will be deleted.')}</p><button className="primary-button" disabled={clear.isPending} onClick={()=>clear.mutate()}>{t('ইতিহাস মুছুন','Delete history')}</button><button className="outline-button" disabled={clear.isPending} onClick={()=>setConfirmClear(false)}>{t('বাতিল','Cancel')}</button></div>:<button className="outline-button" onClick={()=>{clear.reset();setConfirmClear(true);}}>{t('শোনার ইতিহাস পরিষ্কার করুন','Clear listening history')}</button>}
        {clear.isSuccess&&<p role="status" className="subtle-note">{t('শোনার ইতিহাস মুছে ফেলা হয়েছে।','Listening history deleted.')}</p>}{clear.isError&&<p role="alert" className="subtle-note">{t('সংবাদের ইতিহাস সরানো যায়নি।','Story history could not be deleted.')}</p>}<Link className="settings-link" to="/system"><span><SlidersHorizontal size={17}/>{t('সিস্টেমের অবস্থা','System status')}</span><ArrowUpRight size={17}/></Link></section>
    </div>
    <footer className="editorial-footer">{t('শ্রুতি · বাংলাদেশের খবর পড়ার স্থানীয় অ্যাপ। সংবাদ পাঠের কণ্ঠ এখনো যোগ হয়নি।','Shruti · a local reading app for Bangladeshi news. News narration is not yet available.')}</footer>
  </>;
}
