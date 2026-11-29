import {ArrowLeft,ArrowUpRight, Headphones, Moon, Sun} from 'lucide-react';
import {Link,useLocation,useNavigate,useParams} from 'react-router-dom';
import {safeUrl,useApi,type Article,type ArticleAudio} from './api';
import {State} from './components';
import {clockLabel,dateLabel,numberLabel,useLanguage,usePreferences} from './i18n';
import {Art,audioLabel,BookmarkButton,categoryName,QueueButton} from './stories';

export default function Reader(){
  const {id=''}=useParams();const valid=/^\d+$/.test(id); const nav=useNavigate(); const location=useLocation(); const {lang,t}=useLanguage();
  const query=useApi<Article>(`/articles/${id}`,valid); const detail=query.data;
  const audio=useApi<ArticleAudio>(`/audio/${id}`,valid&&detail?.audio_status==='ready');
  const {prefs,change,query:prefQuery}=usePreferences();
  const status=audio.data?.status??detail?.audio_status??'unavailable';
  const dark=prefs.theme==='dark'||(prefs.theme==='system'&&matchMedia('(prefers-color-scheme: dark)').matches);
  const href=safeUrl(detail?.canonical_url);
  const external=<>{t('মূল সংবাদ পড়ুন','Read the original')}<ArrowUpRight size={18}/></>;
  return <div className="reader">
    <div className="reader-nav"><button className="text-link" onClick={()=>location.key==='default'?nav('/discover'):nav(-1)}><ArrowLeft size={17}/>{t('পেছনে','Back')}</button>
      <div className="reader-tools"><button className="icon-button" aria-label={t('অক্ষর ছোট করুন','Decrease text size')} disabled={prefQuery.isPending||change.isPending||prefs.font_size<=14} onClick={()=>change.mutate({font_size:prefs.font_size-2})}>A−</button><button className="icon-button" aria-label={t('অক্ষর বড় করুন','Increase text size')} disabled={prefQuery.isPending||change.isPending||prefs.font_size>=36} onClick={()=>change.mutate({font_size:prefs.font_size+2})}>A+</button><button className="icon-button" aria-label={t('থিম বদলান','Toggle theme')} disabled={prefQuery.isPending||change.isPending} onClick={()=>change.mutate({theme:dark?'light':'dark'})}>{dark?<Sun size={18}/>:<Moon size={18}/>}</button></div>
    </div>
    {change.isError&&<State kind="error" title={t('পছন্দ সংরক্ষণ হয়নি','Preferences were not saved')}/>}
    {!valid ? <State title={t('খবরটি পাওয়া যায়নি','Article not found')}/> :query.isPending?<State kind="loading"/>:query.isError||!detail?<State kind="error" retry={()=>void query.refetch()}/>:<article>
      <p className="eyebrow">{categoryName(detail.category,lang)} <span aria-hidden="true"> / </span> {numberLabel(detail.estimated_reading_minutes,lang)} {t('মিনিট পড়া','min read')}</p>
      <h1 lang="bn">{detail.title}</h1>
      <div className="reader-meta"><Link lang="bn" className="text-link" to={`/newspapers/${detail.source_slug}`}>{detail.source_name_bn}</Link>{detail.published_at&&<time dateTime={detail.published_at}>{dateLabel(detail.published_at,lang)} · {clockLabel(detail.published_at,lang)}</time>}{detail.author&&<span lang="bn">{detail.author}</span>}</div>
      <Art category={detail.category} wide/>
      <div className="reader-actions"><BookmarkButton article={detail} expanded/><QueueButton article={detail}/>{status==='ready'&&!audio.data?.is_demo&&audio.data?.audio_url?<Link className="primary-button" to={`/player?article=${detail.id}`} state={{returnTo:location.pathname}}><Headphones size={18}/>{t('অডিও শুনুন','Listen')}</Link>:<button className="outline-button" disabled><Headphones size={18}/>{status==='ready'?t('অডিও যাচাই হচ্ছে','Checking audio'):audioLabel(status,lang)}</button>}</div>
      <div className="reader-copy" lang="bn">{(detail.permitted_body||detail.excerpt)?.split(/\n\s*\n/).filter(Boolean).map((text,i)=><p key={i}>{text}</p>)}</div>
      {!detail.permitted_body&&<p className="permission-note">{detail.excerpt?t('শুধু অনুমোদিত অংশ দেখানো হচ্ছে।','Only the permitted excerpt is shown.'):t('এখানে শুধু শিরোনামটি দেখানো হচ্ছে।','Only the headline is shown here.')}</p>}
      {href&&<a className="primary-button" href={href} rel="noopener noreferrer" target="_blank">{external}</a>}
    </article>}
  </div>;
}
