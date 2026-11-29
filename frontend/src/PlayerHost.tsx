import {useEffect,useRef} from 'react';
import {useQueryClient} from '@tanstack/react-query';
import {AudioLines,Maximize2,Pause,Play} from 'lucide-react';
import {Link,useLocation} from 'react-router-dom';
import {attachAudio,checkSleep,setRate,skip,togglePlay,useAudio} from './audio';
import {useLanguage,usePreferences} from './i18n';

export function PlayerHost(){
  const ref=useRef<HTMLAudioElement>(null);const client=useQueryClient();const {prefs}=usePreferences();
  useEffect(()=>{if(!useAudio.getState().track)setRate(prefs.playback_speed);},[prefs.playback_speed]);
  useEffect(()=>{
    if(!ref.current)return;
    const detach=attachAudio(ref.current,()=>void client.invalidateQueries({predicate:q=>String(q.queryKey[0]).startsWith('/progress')}));
    const timer=window.setInterval(checkSleep,1000);
    const keyboard=(event:KeyboardEvent)=>{
      const tag=event.target instanceof HTMLElement?event.target:null;
      if(event.defaultPrevented||event.repeat||event.altKey||event.ctrlKey||event.metaKey||event.shiftKey||tag?.closest('button,input,textarea,select,a,summary,[role=slider],[contenteditable=true]')||!useAudio.getState().track)return;
      if(event.code==='Space'){event.preventDefault();togglePlay();}else if(event.key==='ArrowLeft'){event.preventDefault();skip(-15);}else if(event.key==='ArrowRight'){event.preventDefault();skip(15);}
    };
    window.addEventListener('keydown',keyboard);
    return ()=>{window.removeEventListener('keydown',keyboard);window.clearInterval(timer);detach();};
  },[client]);
  return <audio ref={ref} preload="metadata"/>;
}
export function timeLabel(seconds:number,lang:string){
  const f=new Intl.NumberFormat(lang==='bn'?'bn-BD':'en-GB',{minimumIntegerDigits:2,useGrouping:false});
  const whole=Math.max(0,Math.floor(Number.isFinite(seconds)?seconds:0));return `${f.format(Math.floor(whole/60))}:${f.format(whole%60)}`;
}
export function MiniPlayer(){
  const {t,lang}=useLanguage();const location=useLocation();
  const track=useAudio(s=>s.track),position=useAudio(s=>s.position),duration=useAudio(s=>s.duration),playing=useAudio(s=>s.playing);
  if(!track||location.pathname==='/player')return null;
  const href=track.demo?`/player?sample=${encodeURIComponent(track.key.slice(5))}`:`/player?article=${track.articleId}`;
  return <section className="mini-player" aria-label={t('মিনি প্লেয়ার','Mini player')}>
    <span className="sample-icon"><AudioLines size={21}/></span>
    <Link className="mini-title" to={href} state={{returnTo:location.pathname+location.search}}><strong lang="bn">{track.title}</strong><small>{track.demoNarration?t('নমুনা পাঠ · সংবাদ নয়','Sample narration · not news'):track.demo?t('পরীক্ষামূলক সুর · সংবাদ বা কণ্ঠ নয়','Test tone · not news or narration'):track.attribution}</small></Link>
    <span className="mini-clock">{timeLabel(position,lang)} / {timeLabel(duration||track.duration,lang)}</span>
    <button className="icon-button" onClick={togglePlay} aria-label={playing?t('বিরতি','Pause'):t('চালান','Play')}>{playing?<Pause size={19}/>:<Play size={19}/>}</button><Link className="icon-button mini-expand" to={href} state={{returnTo:location.pathname+location.search}} aria-label={t('পুরো প্লেয়ার খুলুন','Open full player')}><Maximize2 size={18}/></Link>
  </section>;
}
