import type {ReactNode} from 'react';
import {ArrowUpRight, AudioLines, CircleAlert, Headphones, Newspaper, Radio} from 'lucide-react';
import {Link} from 'react-router-dom';
import {useLanguage} from './i18n';

export function Signal({variant='dawn', className=''}:{variant?:'dawn'|'dusk'|'neutral';className?:string}) {
  return <svg className={`signal signal-${variant} ${className}`} viewBox="0 0 600 360" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <path d="M0 246h600M0 280h600M0 314h600M0 348h600M162 0v360M237 0v360M312 0v360M387 0v360M462 0v360M537 0v360" className="signal-grid"/>
    <circle cx="435" cy="239" r="48" className="signal-orb"/>
    {[68,92,116,140,164,188,212,236].map(r=><path key={r} d={`M${435-r} 239 A${r} ${r} 0 0 1 ${435+r} 239`} className="signal-arc"/>)}
    <path d="M0 259h75l10-8 10 15 11-13 8 6h92l10-17 10 37 13-49 12 40 11-11h27l12-18 9 30 11-64 12 81 13-50 11 21h33l11-10 12 19 15-53 12 78 13-47 12 13h50l10-10 10 19 11-9h65" className="signal-wave"/>
    <circle cx="435" cy="239" r="5" className="signal-point"/><path d="M435 18v13m-6-6h12M570 114v12m-6-6h12M218 174v14m-7-7h14" className="signal-mark"/>
  </svg>;
}
export function State({kind='empty', title, children, retry}:{kind?:'empty'|'error'|'loading';title?:string;children?:ReactNode;retry?:()=>void}) {
  const {t}=useLanguage();
  const Icon=kind==='error' ? CircleAlert : kind==='loading' ? Radio : Newspaper;
  return <div className={`state state-${kind}`} role={kind==='error'?'alert':'status'}><span className="state-icon"><Icon size={20}/></span><div><strong>{title ?? (kind==='error'?t('তথ্য আনা যায়নি','Could not load data'):kind==='loading'?t('তথ্য আনা হচ্ছে…','Loading…'):t('এখনো কোনো খবর নেই','No stories yet'))}</strong>{children && <div className="state-detail">{children}</div>}{retry && <button className="text-link" onClick={retry}>{t('আবার চেষ্টা করুন','Try again')}</button>}</div></div>;
}
export function Section({kicker,title,link,children}:{kicker?:string;title:string;link?:{to:string;label:string};children:ReactNode}) {
  return <section className="section"><div className="section-head"><div>{kicker&&<p className="eyebrow">{kicker}</p>}<h2>{title}</h2></div>{link&&<Link className="text-link" to={link.to}>{link.label}<ArrowUpRight size={16}/></Link>}</div>{children}</section>;
}
export function PageHeading({kicker,title,description,icon}:{kicker:string;title:string;description:string;icon?:ReactNode}) {
  return <header className="page-heading"><div><p className="eyebrow">{kicker}</p><h1>{title}</h1><p className="intro">{description}</p></div>{icon&&<span className="heading-icon">{icon}</span>}</header>;
}
export function SampleEntry() {
  const {t}=useLanguage();
  return <Link className="sample-entry" to="/player" state={{returnTo:'/'}}><span className="sample-icon"><Headphones size={24}/></span><span><strong>{t('ডেমো প্লেয়ার','Demo player')}</strong><small>{t('পরীক্ষামূলক সুর · সংবাদ বা কণ্ঠ নয়','Test tones · not news or narration')}</small></span><ArrowUpRight size={18}/></Link>;
}
export function BrandMark() {return <span className="brand-mark"><AudioLines size={23} strokeWidth={1.8}/></span>;}
