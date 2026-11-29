import {useEffect,useState} from 'react';
import {useQueries} from '@tanstack/react-query';
import {AudioLines, ChevronDown, Clock, Headphones, ListMusic, Pause, Play, RotateCcw, RotateCw, SkipBack, SkipForward, Volume2} from 'lucide-react';
import {Link,useLocation,useSearchParams} from 'react-router-dom';
import {api,audioUrl,speeds,useApi,type Article,type ArticleAudio,type Collection,type Items,type LibraryQueue,type Progress,type Sample} from './api';
import {loadTrack,seek,setPlaylist,setRate,setSleep,setVolume,skip,stepTrack,togglePlay,useAudio,type Track} from './audio';
import {Signal,State} from './components';
import {numberLabel,useLanguage} from './i18n';
import {QueueList} from './Library';
import {timeLabel} from './PlayerHost';
import {audioLabel,BookmarkButton} from './stories';

function sampleTrack(s:Sample):Track|null {const url=audioUrl(s.audio_url);return url&&s.is_demo?{key:`demo:${s.id}`,title:s.title,attribution:s.id.endsWith('-narration')?'স্থানীয় নমুনা পাঠ · সংবাদ নয়':'পরীক্ষামূলক সুর · সংবাদ নয়',url,duration:s.duration_seconds,demo:true,demoNarration:s.id.endsWith('-narration')}:null;}
function articleTrack(a:Article|undefined,meta:ArticleAudio|undefined):Track|null {
  const url=audioUrl(meta?.audio_url);
  return a&&meta&&meta.status==='ready'&&!meta.is_demo&&url?{key:`article:${a.id}`,title:a.title,attribution:a.source_name_bn,url,duration:meta.duration_seconds??0,demo:false,articleId:a.id,assetId:meta.audio_asset_id??meta.id??null,voice:meta.voice_id}:null;
}
export default function Player(){
  const [search,setSearch]=useSearchParams();const location=useLocation(); const {lang,t}=useLanguage();
  const {track,position,duration,playing,rate,volume,sleepUntil,error}=usePlayerState();
  const [queueOpen,setQueueOpen]=useState(false);
  const articleId=search.get('article');const requestedSample=search.get('sample');
  const isArticle=!!articleId&&/^\d+$/.test(articleId);
  const article=useApi<Article>(`/articles/${articleId}`,isArticle);
  const articleAudio=useApi<ArticleAudio>(`/audio/${articleId}`,isArticle);
  const history=useApi<Collection<Progress>>('/progress?limit=100',isArticle);
  const samples=useApi<Items<Sample>>('/audio/samples',!isArticle);
  const queue=useApi<Collection<LibraryQueue>>('/queue?limit=100',isArticle);
  const queuedReady=(queue.data?.items??[]).filter(q=>q.article?.audio_status==='ready'&&q.article_id!==Number(articleId));
  const queueAudio=useQueries({queries:queuedReady.map(q=>({queryKey:[`/audio/${q.article_id}`],queryFn:({signal}:{signal:AbortSignal})=>api<ArticleAudio>(`/audio/${q.article_id}`,'GET',undefined,signal)}))});
  const demos=samples.data?.items.filter(s=>sampleTrack(s))??[];
  const target=useAudio(s=>s.track?.key);
  const chosen=demos.find(s=>s.id===requestedSample)||demos.find(s=>`demo:${s.id}`===target)||demos[0];
  const readyStory=articleTrack(article.data,articleAudio.data);
  const resume=history.data?.items.find(p=>p.article_id===Number(articleId)&&!p.completed)?.position_seconds;
  const wanted=isArticle?readyStory:chosen?sampleTrack(chosen):null;
  const wantedKey=wanted?.key??null;
  useEffect(()=>{if(wanted&&(!isArticle||!history.isFetching))loadTrack(wanted,resume);},[wantedKey,history.isPending,history.isFetching,resume]); // load only on track identity / initial progress
  const current=isArticle?(track?.key===readyStory?.key?track:null):(track?.demo&&track.key===wantedKey?track:null);
  const available=!!current&&!!duration;
  const selectedSample=!isArticle?chosen:undefined;
  const title=(isArticle?article.data?.title:chosen?.title)??t('প্লেয়ার','Player');
  const narration=selectedSample?.id.endsWith('-narration');
  const credits=isArticle?article.data?.source_name_bn:narration?t('অনুমোদিত নমুনা পাঠ · সংবাদ নয়','Authorized sample narration · not news'):t('পরীক্ষামূলক সুর · সংবাদ বা কণ্ঠ নয়','Test tone · not news or narration');
  const storyPlaylist:{id:number;t:Track}[]=(queue.data?.items??[]).flatMap(q=>{
    const other=queuedReady.findIndex(x=>x.id===q.id);
    const asset=q.article_id===Number(articleId)?readyStory:articleTrack(q.article,queueAudio[other]?.data);
    return asset?[{id:q.article_id,t:asset}]:[];
  });
  const playlist=isArticle?storyPlaylist.map(s=>s.t):demos.flatMap(s=>sampleTrack(s)??[]);
  const playlistSignature=JSON.stringify(playlist);
  useEffect(()=>setPlaylist(JSON.parse(playlistSignature) as Track[]),[playlistSignature]);
  const index=playlist.findIndex(a=>a.key===current?.key);
  useEffect(()=>{
    const advance=(event:Event)=>{const next=(event as CustomEvent<Track>).detail;
      setSearch(next.demo?{sample:next.key.slice(5)}:{article:String(next.articleId)},{replace:true,state:location.state});
    };
    window.addEventListener('shruti:advance',advance);
    return ()=>window.removeEventListener('shruti:advance',advance);
  },[setSearch,location.state]);
  const dest=typeof location.state?.returnTo==='string'&&/^\/(?!\/)/.test(location.state.returnTo)?location.state.returnTo:'/';
  const isLoading=isArticle?(article.isPending||articleAudio.isPending):samples.isPending;
  const queryError=isArticle?(article.isError||articleAudio.isError):samples.isError;
  return <div className="player-screen">
    <div className="player-top"><Link className="text-link" to={dest}><ChevronDown size={19}/>{t('প্লেয়ার ছোট করুন','Minimize player')}</Link><span className="eyebrow"><Headphones size={15}/>{t('শোনার ঘর','LISTENING ROOM')}</span></div>
    <div className="player-layout"><div className="player-art"><Signal variant="dusk"/><div className="player-art-caption"><AudioLines size={24}/><span>{t('শ্রুতি তরঙ্গ','SHRUTI SIGNAL')}</span></div><small>{t('স্থানীয় অডিও','LOCAL AUDIO')}</small></div>
      <div className="player-main"><p className="eyebrow">{isArticle?t('সংবাদের অডিও','STORY AUDIO'):t('লোকাল ডেমো','LOCAL DEMO')}</p><h1 lang={isArticle||selectedSample?'bn':undefined}>{title}</h1>{credits&&<p className="intro">{credits}</p>}
      {isLoading?<State kind="loading"/>:queryError?<State kind="error" retry={()=>{if(isArticle){void article.refetch();void articleAudio.refetch();}else void samples.refetch();}}/>:!wanted?<State title={isArticle?audioLabel(articleAudio.data?.status==='ready'?'unavailable':articleAudio.data?.status??'unavailable',lang):t('কোনো ডেমো অডিও নেই','No demo audio available')}/>:<p className="player-narrator">{isArticle&&current?.voice?`${t('কণ্ঠ','Voice')}: ${current.voice}`:!isArticle&&!narration?t('বর্ণনাকারী নেই','No narrator'):t('কণ্ঠের তথ্য নেই','Narrator not specified')}</p>}
      {error&&current&&<p className="play-error" role="alert">{t('অডিও চালু হয়নি। আবার চালিয়ে দেখুন।','Audio did not start. Try pressing Play again.')}</p>}
      <label className="sr-only" htmlFor="seek">{t('অডিওর অবস্থান','Playback position')}</label><input className="seek" id="seek" type="range" min={0} max={available?duration:1} step="0.1" value={available?position:0} disabled={!available} onChange={e=>seek(Number(e.currentTarget.value))}/>
      <div className="time-pair"><span>{timeLabel(current?position:0,lang)}</span><span>−{timeLabel(current?(duration||current.duration)-position:0,lang)}</span></div>
      <div className="transport">
        <button className="icon-button" aria-label={t('আগের অডিও','Previous audio')} disabled={index<=0} onClick={()=>stepTrack(-1)}><SkipBack size={20}/></button>
        <button className="icon-button skip-time" aria-label={t('১৫ সেকেন্ড পেছনে','Back 15 seconds')} disabled={!available} onClick={()=>skip(-15)}><RotateCcw size={27}/><small>{numberLabel(15,lang)}</small></button>
        <button className="primary-button play-toggle" aria-label={current&&playing?t('বিরতি','Pause'):t('চালান','Play')} disabled={!current} onClick={togglePlay}>{current&&playing?<Pause size={24} fill="currentColor"/>:<Play size={24} fill="currentColor"/>}</button>
        <button className="icon-button skip-time" aria-label={t('১৫ সেকেন্ড সামনে','Forward 15 seconds')} disabled={!available} onClick={()=>skip(15)}><RotateCw size={27}/><small>{numberLabel(15,lang)}</small></button>
        <button className="icon-button" aria-label={t('পরের অডিও','Next audio')} disabled={index<0||index+1>=playlist.length} onClick={()=>stepTrack(1)}><SkipForward size={20}/></button>
      </div>
      <div className="player-options"><label className="setting-input">{t('শোনার গতি','Playback speed')}<select aria-label={t('শোনার গতি','Playback speed')} disabled={!current} value={rate} onChange={e=>setRate(Number(e.currentTarget.value))}>{speeds.map(s=><option key={s} value={s}>{numberLabel(s,lang)}×</option>)}</select></label>
      <label className="setting-input"><span><Clock size={15}/>{t('ঘুমের সময়সীমা','Sleep timer')}</span><select aria-label={t('ঘুমের সময়সীমা','Sleep timer')} disabled={!current} value={sleepUntil?String(Math.max(5,Math.ceil((sleepUntil-Date.now())/300000)*5)):'0'} onChange={e=>setSleep(Number(e.currentTarget.value))}><option value="0">{t('বন্ধ','Off')}</option>{Array.from({length:12},(_,i)=>(i+1)*5).map(n=><option key={n} value={n}>{numberLabel(n,lang)} {t('মিনিট','min')}</option>)}</select></label>
      <label className="setting-input volume"><span><Volume2 size={16}/>{t('ভলিউম','Volume')}</span><input type="range" min={0} max={1} step={.05} value={volume} disabled={!current} onChange={e=>setVolume(Number(e.currentTarget.value))}/></label>
      <button className="outline-button" aria-expanded={queueOpen} onClick={()=>setQueueOpen(v=>!v)}><ListMusic size={18}/>{t('সারি','Queue')}</button>{isArticle&&article.data&&<BookmarkButton article={article.data}/>}
      </div></div></div>
    {queueOpen&&<section className="player-queue"><h2>{t('শোনার সারি','Listening queue')}</h2><QueueList/></section>}
    {!isArticle&&demos.length>0&&<section className="sample-shelf"><h2>{t('ডেমো অডিও','Demo audio')}</h2><p className="subtle-note">{t('ডেমো অডিও সংবাদ নয়। পরীক্ষামূলক সুর আলাদা করে চিহ্নিত।','Demo audio is not news. Test tones are labeled separately.')}</p><div className="chip-row">{demos.map(s=><button key={s.id} className="chip" lang="bn" aria-pressed={s.id===chosen?.id} onClick={()=>setSearch({sample:String(s.id)},{replace:true,state:location.state})}>{s.title}</button>)}</div></section>}
    {selectedSample&&(selectedSample.paragraphs?.length||selectedSample.text)&&<section className="demo-passage"><h2>{t('নমুনা পাঠ','Demo passage')}</h2><p className="subtle-note">{narration?t('সময়ের তথ্য থাকলে কেবল অনুচ্ছেদ হাইলাইট হয়।','Only paragraphs with timing data are highlighted.'):t('হাইলাইট কেবল সময় মেলানোর পরীক্ষা, কণ্ঠের সঙ্গে মেলানো নয়।','Highlighting tests paragraph timing, not speech alignment.')}</p>{(selectedSample.paragraphs??selectedSample.text?.split('\n\n')??[]).map((p,i)=><p lang="bn" key={i} data-active-paragraph={available&&!!selectedSample.paragraph_timings?.some(r=>r.paragraph_index===i&&Number.isFinite(r.start_seconds)&&Number.isFinite(r.end_seconds)&&r.start_seconds>=0&&r.end_seconds<=duration&&position>=r.start_seconds&&position<r.end_seconds)}>{p}</p>)}</section>}
  </div>;
}
function usePlayerState(){
  const track=useAudio(s=>s.track),position=useAudio(s=>s.position),duration=useAudio(s=>s.duration),playing=useAudio(s=>s.playing),rate=useAudio(s=>s.rate),volume=useAudio(s=>s.volume),sleepUntil=useAudio(s=>s.sleepUntil),error=useAudio(s=>s.error);
  return {track,position,duration,playing,rate,volume,sleepUntil,error};
}
