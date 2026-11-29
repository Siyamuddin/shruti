import {Mic2,Radio} from 'lucide-react';
import {PageHeading,Signal,State} from './components';
import {useLanguage,usePreferences} from './i18n';
import {type Items,type Voice,useApi} from './api';

const planned=[
  ['আরিফ','Arif','শান্ত পুরুষ কণ্ঠ','Calm male narrator','ধীর, স্থির উচ্চারণ।','Even pacing and a steady delivery.'],
  ['নাবিলা','Nabila','উষ্ণ নারী কণ্ঠ','Warm female narrator','নরম, সহজ ভঙ্গি।','A warm, clear reading style.'],
  ['ফারহান','Farhan','সংবাদপাঠক','Professional newsreader','স্পষ্ট ও সংযত সংবাদপাঠ।','Clear, measured news delivery.'],
  ['মেহজাবিন','Mehjabin','আলাপি নারী কণ্ঠ','Conversational female narrator','কথোপকথনের মতো স্বাভাবিক।','A natural, conversational read.'],
];
export default function Voices(){
  const {t}=useLanguage();const {prefs,query,change}=usePreferences();
  const catalog=useApi<Items<Voice>>('/voices');
  const ids=['arif','nabila','farhan','mehjabin'];
  const names=planned.map(([bn,en,detailBn,detailEn,dBn,dEn],i)=>{const id=ids[i];const remote=catalog.data?.items.find(v=>v.id===id&&v.status==='planned');return {id,name:t(remote?.name_bn??bn,remote?.name_en??en),detail:t(remote?.description_bn??detailBn,remote?.description_en??detailEn),note:t(dBn,dEn)};});
  return <><PageHeading kicker={t('ভবিষ্যতের শ্রুতি','SHRUTI IN THE FUTURE')} title={t('বাংলা কণ্ঠ','Bengali voices')} description={t('এই পরিচয়গুলো কাল্পনিক। এখনো কোনো কণ্ঠ বা নমুনা চালু হয়নি।','These profiles are fictional. No voices or previews are available.')} icon={<Mic2 size={27}/>}/>{change.isError&&<State kind="error" title={t('কণ্ঠের পছন্দ সংরক্ষণ হয়নি','Voice preference not saved')}/>}<div className="voice-grid">{names.map(({id,name,detail,note},i)=><article className="voice-card" key={id}><div className={`voice-art art-${i}`}><Signal variant={i%2?'dusk':'dawn'}/><Radio size={28}/></div><div className="voice-copy"><span className="badge">{t('পরিকল্পিত','Planned')}</span><h2>{name}</h2><p>{detail}</p><small>{note}</small><button className="outline-button" type="button" disabled={query.isPending||query.isError||change.isPending} aria-pressed={prefs.preferred_voice===id} onClick={()=>change.mutate({preferred_voice:prefs.preferred_voice===id?null:id})}>{prefs.preferred_voice===id?t('ভবিষ্যতের পছন্দ','Future preference saved'):t('ভবিষ্যতের জন্য রাখুন','Prefer for the future')}</button></div></article>)}</div></>;
}
