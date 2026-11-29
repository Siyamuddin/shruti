import {useEffect, useState} from 'react';
import {useMutation,useQueryClient} from '@tanstack/react-query';
import {api, defaults, useApi, type Prefs} from './api';

export function useLanguage() {
  const {data} = useApi<Prefs>('/preferences');
  const lang = data?.language ?? defaults.language;
  return {lang, t:(bn:string,en:string)=>lang === 'bn' ? bn : en};
}
export function usePreferences() {
  const query = useApi<Prefs>('/preferences');
  const client = useQueryClient();
  const change = useMutation({ mutationFn:(patch:Partial<Prefs>)=>api<Prefs>('/preferences','PUT',patch), onSuccess:(prefs)=>client.setQueryData(['/preferences'],prefs) });
  return {query, prefs:query.data ?? defaults, change};
}
export function useApplyPreferences() {
  const {prefs} = usePreferences();
  const [systemDark,setSystemDark] = useState(()=>matchMedia('(prefers-color-scheme: dark)').matches);
  useEffect(()=>{ const media=matchMedia('(prefers-color-scheme: dark)'); const update=()=>setSystemDark(media.matches); media.addEventListener('change',update); return ()=>media.removeEventListener('change',update); },[]);
  useEffect(()=>{
    document.documentElement.lang = prefs.language;
    document.documentElement.dataset.theme = prefs.theme === 'system' ? (systemDark ? 'dark':'light') : prefs.theme;
    document.documentElement.style.setProperty('--reading-size', `${prefs.font_size}px`);
  },[prefs.language,prefs.theme,prefs.font_size,systemDark]);
}
export function dateLabel(value:string|Date, lang:string, compact=false) {
  const date = new Date(value);
  if (Number.isNaN(date.valueOf())) return '—';
  return new Intl.DateTimeFormat(lang === 'bn' ? 'bn-BD' : 'en-GB', {timeZone:'Asia/Dhaka',month:'long',day:'numeric', ...(compact ? {} : {weekday:'long',year:'numeric'})}).format(date);
}
export function clockLabel(value:string|Date, lang:string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? '—' : new Intl.DateTimeFormat(lang === 'bn' ? 'bn-BD' : 'en-GB', {timeZone:'Asia/Dhaka',hour:'numeric',minute:'2-digit'}).format(date);
}
export function numberLabel(value:number,lang:string) { return new Intl.NumberFormat(lang === 'bn' ? 'bn-BD' : 'en-GB').format(value); }
