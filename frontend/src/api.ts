import { keepPreviousData, useQuery } from '@tanstack/react-query';

export type Voice={id:string;name_bn:string;name_en:string;description_bn:string;description_en:string;status:string};
export type AudioStatus = 'unavailable'|'pending'|'generating'|'ready'|'failed'|'cancelled';
export type Article = {
  id:number; title:string; excerpt:string|null; permitted_body:string|null; canonical_url:string; author:string|null;
  image_url:string|null; category:string; published_at:string|null; fetched_at:string; estimated_reading_minutes:number;
  content_permission:string; source_slug:string; source_name_bn:string; audio_status:AudioStatus; is_bookmarked:boolean; is_queued:boolean;
};
export type Category = { slug:string; name_bn:string; name_en:string };
export type Source = Category & { website_url:string; feed_url?:string|null; enabled:boolean; article_count:number; last_success_at?:string|null; last_fetched_at?:string|null; last_error?:string|null; health_status?:string; verification?:{status:string} };
export type Edition = { id:number; edition_date:string; edition_type:'morning'|'evening'; title:string; articles?:Article[]; items?:Article[] };
export type Today = {edition_date?:string; morning:Edition|null; evening:Edition|null};
export type LibraryQueue = {id:number; article_id:number; article?:Article; sort_order:number; added_at:string};
export type Progress = {article_id:number; article?:Article; position_seconds:number; completed:boolean; updated_at:string; audio_asset_id:number|null};
export type Timing = {paragraph_index:number;start_seconds:number;end_seconds:number};
export type Sample = {id:string;title:string;description:string;duration_seconds:number;audio_url:string;is_demo:boolean;paragraph_timings?:Timing[]|null;paragraphs?:string[];text?:string};
export type ArticleAudio = { status:AudioStatus; id?:number; audio_asset_id?:number|null; audio_url?:string|null; duration_seconds?:number|null; voice_id?:string|null; is_demo?:boolean };
export type Prefs = {language:'bn'|'en'; theme:'light'|'dark'|'system';font_size:number;playback_speed:number;preferred_voice:string|null;preferred_categories:string[];preferred_sources?:string[];auto_refresh?:boolean;audio_cache_limit_mb?:number};
export type Collection<T> = {items:T[];total:number;limit:number;offset:number};
export type Items<T> = {items:T[]};
export const defaults:Prefs = { language:'bn',theme:'system',font_size:20,playback_speed:1,preferred_voice:null,preferred_categories:[] };
export const speeds = [0.75,1,1.25,1.5,1.75,2,2.5,3];

export async function api<T>(path:string, method='GET', data?:unknown, signal?:AbortSignal):Promise<T> {
  const response = await fetch(`/api/v1${path}`, { method, signal, ...(data === undefined ? {} : {headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}) });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.status === 204 ? undefined as T : response.json();
}
export function useApi<T>(path:string, enabled = true, keep = false) {
  return useQuery({queryKey:[path], queryFn:({signal})=>api<T>(path,'GET',undefined,signal), enabled, placeholderData: keep ? keepPreviousData : undefined});
}
export const params = (path:string, values:Record<string,string|number|undefined>) => {
  const q = new URLSearchParams();
  for (const [key,value] of Object.entries(values)) if (value !== undefined && value !== '') q.set(key,String(value));
  return q.size ? `${path}?${q}` : path;
};
export function safeUrl(value:string|null|undefined) {
  if (!value) return undefined;
  try { const url = new URL(value); return ['https:','http:'].includes(url.protocol) && !url.username && !url.password ? url.href : undefined; }
  catch { return undefined; }
}
export function audioUrl(value:string|null|undefined) {
  if (!value?.startsWith('/api/v1/audio/')) return undefined;
  const url = new URL(value, location.origin);
  return url.origin === location.origin && url.pathname.startsWith('/api/v1/audio/') ? `${url.pathname}${url.search}` : undefined;
}
