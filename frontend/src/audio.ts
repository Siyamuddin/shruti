import {create} from 'zustand';
import {persist} from 'zustand/middleware';
import {api,audioUrl} from './api';

export type Track={key:string; title:string; attribution:string; url:string; duration:number; demo:boolean; demoNarration?:boolean; articleId?:number; assetId?:number|null; voice?:string|null};
type AudioState={track:Track|null;position:number;duration:number;playing:boolean;rate:number;volume:number;sleepUntil:number|null;error:boolean;localPositions:Record<string,number>};
export const useAudio=create<AudioState>()(persist<AudioState,[],[],Pick<AudioState,'track'|'localPositions'|'volume'|'rate'>>(()=>({track:null,position:0,duration:0,playing:false,rate:1,volume:.85,sleepUntil:null,error:false,localPositions:{}}),{
  name:'shruti.player.v1', partialize:s=>({track:s.track,localPositions:s.localPositions,volume:s.volume,rate:s.rate}),
}));
let node:HTMLAudioElement|null=null;
let queuedSeek:number|null=null;
let lastFlush=0;
let lastStoredSecond=-1;
let flushChain=Promise.resolve();
let playlist:Track[]=[];
let notifyProgress=()=>{};
export const setPlaylist=(tracks:Track[])=>{playlist=tracks;setMediaHandlers();};
function neighbor(direction:number){const i=playlist.findIndex(t=>t.key===useAudio.getState().track?.key);return i<0?undefined:playlist[i+direction];}
export function stepTrack(direction:number,autoplay=useAudio.getState().playing){
  const next=neighbor(direction);if(!next)return;
  loadTrack(next,undefined,autoplay);window.dispatchEvent(new CustomEvent<Track>('shruti:advance',{detail:next}));
}

function remember(force=false, completed=false){
  const {track}=useAudio.getState();
  if(!track||!node||node.readyState===0)return;
  const pos=node.currentTime;
  if(!force&&lastStoredSecond===Math.floor(pos))return;
  lastStoredSecond=Math.floor(pos);
  const values={...useAudio.getState().localPositions};
  delete values[track.key];values[track.key]=completed?0:pos;
  useAudio.setState({localPositions:Object.fromEntries(Object.entries(values).slice(-40))});
}
function flush(completed=false,force=false){
  const {track}=useAudio.getState();
  remember(true,completed);
  if(!node||!track?.articleId||track.demo||node.readyState===0||!Number.isFinite(node.currentTime)||(!completed&&node.currentTime===0))return;
  if(!force&&Date.now()-lastFlush<7000)return;
  lastFlush=Date.now();
  const path=`/progress/${track.articleId}`;
  const body={audio_asset_id:track.assetId??null,position_seconds:node.currentTime,completed};
  flushChain=flushChain.then(()=>api(path,'PUT',body)).then(()=>notifyProgress()).catch(()=>{/* the local resume position is retained */});
}
function media(){return 'mediaSession' in navigator ? navigator.mediaSession : null;}
function setMediaHandlers(){
  const s=media();if(!s)return;
  const handlers:Partial<Record<MediaSessionAction,MediaSessionActionHandler|null>>={play:()=>void play(),pause:()=>node?.pause(),seekbackward:e=>skip(-Math.abs(e.seekOffset??15)),seekforward:e=>skip(e.seekOffset??15),seekto:e=>{if(e.seekTime!==undefined)seek(e.seekTime);},previoustrack:neighbor(-1)?()=>stepTrack(-1):null,nexttrack:neighbor(1)?()=>stepTrack(1):null};
  for(const [action,handler] of Object.entries(handlers))try{s.setActionHandler(action as MediaSessionAction,handler);}catch{/* unsupported on this device */}
}
function mediaPosition(){
  const s=media();const a=node;if(!s||!a||!Number.isFinite(a.duration)||a.duration<=0)return;
  try{s.setPositionState({duration:a.duration,playbackRate:a.playbackRate,position:Math.min(a.duration,a.currentTime)});}catch{/* optional feature */}
}
function metadata(track:Track|null){const s=media();if(!s)return;s.metadata=track&&typeof MediaMetadata==='function'?new MediaMetadata({title:track.title,artist:track.attribution,album:'শ্রুতি · Shruti'}):null;}
export function attachAudio(audio:HTMLAudioElement,onProgress:()=>void){
  node=audio;notifyProgress=onProgress;
  const {track,volume,rate,localPositions}=useAudio.getState();
  audio.volume=volume;audio.playbackRate=rate;setMediaHandlers();
  const onTime=()=>{useAudio.setState({position:audio.currentTime});remember();if(useAudio.getState().track?.articleId&&Date.now()-lastFlush>=7000)flush();mediaPosition();};
  const onMeta=()=>{
    const d=Number.isFinite(audio.duration)?audio.duration:0;
    useAudio.setState({duration:d});
    if(queuedSeek!==null&&d>0){const p=queuedSeek;queuedSeek=null;seek(p);}
  };
  const onPlay=()=>{useAudio.setState({playing:true,error:false});const s=media();if(s)s.playbackState='playing';};
  const onPause=()=>{useAudio.setState({playing:false});const s=media();if(s)s.playbackState='paused';if(!audio.ended)flush(false,true);};
  const onEnd=()=>{useAudio.setState({playing:false});flush(true,true);stepTrack(1,true);};
  const onError=()=>useAudio.setState({error:true,playing:false});
  const onHide=()=>{if(document.visibilityState==='hidden'&&!audio.ended)flush(false,true);};
  const listeners={timeupdate:onTime,loadedmetadata:onMeta,durationchange:onMeta,playing:onPlay,pause:onPause,ended:onEnd,error:onError};
  for(const [event,handler] of Object.entries(listeners))audio.addEventListener(event,handler);
  document.addEventListener('visibilitychange',onHide);
  if(track&&audioUrl(track.url)){
    queuedSeek=localPositions[track.key]??0;
    if(audio.getAttribute('src')!==track.url)audio.src=track.url;else if(audio.readyState>=1)onMeta();
    metadata(track);
  }
  return ()=>{for(const [event,handler] of Object.entries(listeners))audio.removeEventListener(event,handler);document.removeEventListener('visibilitychange',onHide);notifyProgress=()=>{};node=null;};
}
export function loadTrack(track:Track,resume?:number,autoplay=false){
  const url=audioUrl(track.url);if(!node||!url)return;
  const old=useAudio.getState();
  if(old.track?.key===track.key&&node.getAttribute('src')===url){if(autoplay)void play();return;}
  if(!node.ended)flush(false,true);node.pause();lastFlush=Date.now();lastStoredSecond=-1;
  queuedSeek=old.localPositions[track.key]??resume??0;
  useAudio.setState({track:{...track,url},position:0,duration:0,error:false,playing:false});
  node.src=url;node.playbackRate=old.rate;metadata(track);setMediaHandlers();
  if(autoplay)void play();
}
export async function play(){
  if(!node?.getAttribute('src'))return;
  try{await node.play();}catch(e){if(!(e instanceof DOMException)||e.name!=='AbortError')useAudio.setState({error:true,playing:false});}
}
export function togglePlay(){if(!node)return;if(node.paused)void play();else node.pause();}
export function seek(position:number){if(!node||!Number.isFinite(node.duration)||!Number.isFinite(position))return;node.currentTime=Math.max(0,Math.min(node.duration,position));useAudio.setState({position:node.currentTime});mediaPosition();}
export function skip(seconds:number){if(node)seek(node.currentTime+seconds);}
export function setRate(rate:number){if(!Number.isFinite(rate))return;if(node)node.playbackRate=rate;useAudio.setState({rate});mediaPosition();}
export function setVolume(volume:number){if(node)node.volume=volume;useAudio.setState({volume});}
export function setSleep(minutes:number){useAudio.setState({sleepUntil:minutes?Date.now()+minutes*60_000:null});}
export function checkSleep(){const deadline=useAudio.getState().sleepUntil;if(deadline&&Date.now()>=deadline){node?.pause();setSleep(0);}}
export async function clearLocalProgress(){
  node?.pause();seek(0);useAudio.setState({localPositions:{}});await flushChain;
}
