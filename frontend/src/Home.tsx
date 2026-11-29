import {ArrowRight, ArrowUpRight, MoonStar, Radio, Sunrise} from 'lucide-react';
import {Link} from 'react-router-dom';
import {useApi, type Article, type Collection, type Today} from './api';
import {Signal, Section, State, SampleEntry} from './components';
import {dateLabel, numberLabel, useLanguage} from './i18n';
import {DiscoveryShelves,ResumeShelf} from './HomeShelves';
import {StoryGrid} from './stories';

export default function Home() {
  const {lang,t}=useLanguage();
  const now=new Date();
  const hour=Number(new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Dhaka',hour:'numeric',hourCycle:'h23'}).format(now));
  const greeting=hour < 12 ? t('শুভ সকাল','Good morning') : hour < 17 ? t('শুভ বিকেল','Good afternoon') : t('শুভ সন্ধ্যা','Good evening');
  const edition=useApi<Today>('/editions/today');
  const articles=useApi<Collection<Article>>('/articles?limit=6');
  return <>
    <header className="home-heading"><div><p className="eyebrow"><span className="status-dot"/>{dateLabel(now,lang)}</p><h1>{greeting}</h1><p className="intro">{t('খবর পড়ুন, খবর শুনুন।','Read the news. Listen to the news.')}</p></div><Link className="outline-button home-browse" to="/discover">{t('খবর খুঁজুন','Discover stories')}<ArrowUpRight size={17}/></Link></header>
    <Section kicker={t('বাংলাদেশ সময় অনুযায়ী','On Bangladesh time')} title={t('আজকের সংস্করণ','Today’s editions')}>
      <div className="edition-grid">{(['morning','evening'] as const).map((time)=>{
        const morning=time==='morning', past=hour>=(morning?6:18), data=edition.data?.[time], stories=data?.articles??data?.items??[];
        const title=morning?t('আজকের সকালের সংবাদ','This morning’s news'):t('আজকের সন্ধ্যার সংবাদ','This evening’s news');
        const Icon=morning ? Sunrise : MoonStar;
        return <div className={`edition ${morning?'dawn':'dusk'}`} key={time}><Signal variant={morning?'dawn':'dusk'}/><div className="edition-content"><div className="edition-meta"><Icon size={19}/><span>{morning?t('সকাল ৬টা','06:00 AM'):t('সন্ধ্যা ৬টা','06:00 PM')}</span></div><h3>{title}</h3><p>{edition.isError?t('সংস্করণের তথ্য আনা যায়নি','Edition could not be loaded'):edition.isPending?t('সংস্করণ লোড হচ্ছে','Loading edition'):stories.length?`${numberLabel(stories.length,lang)} ${t('টি খবর','stories')}`:!past?t('প্রকাশের অপেক্ষায়','Scheduled'):t('এখনো কোনো খবর যোগ হয়নি','No stories added yet')}</p>{stories.length>0&&<Link className="edition-link" to={`/edition/${time}`} aria-label={title}><ArrowRight size={18}/></Link>}</div></div>;
      })}</div>
    </Section>
    <ResumeShelf/>
    <Section kicker={t('প্রকাশের সময় অনুযায়ী','By publication time')} title={t('সর্বশেষ খবর','Latest stories')} link={{to:'/discover',label:t('সব খবর','All stories')}}>
      {articles.isPending?<State kind="loading"/>:articles.isError?<State kind="error" retry={()=>void articles.refetch()}/>:articles.data.items.length ? <><StoryGrid articles={articles.data.items.slice(0,3)}/>{articles.data.items.length>3&&<div className="home-list">{articles.data.items.slice(3).map(a=><Link key={a.id} to={`/article/${a.id}`}><strong lang="bn">{a.title}</strong><small>{a.source_name_bn}</small><ArrowRight size={16}/></Link>)}</div>}</>:<State>{t('যাচাই করা সংবাদসূত্র থেকে খবর এলে এখানে দেখা যাবে।','Stories will appear here when verified publishers provide them.')}</State>}
    </Section>
    <Section kicker={t('শ্রুতির শোনার অভিজ্ঞতা','Try the listening experience')} title={t('শুনে দেখুন','Listen to a sample')}><SampleEntry/></Section>
    <DiscoveryShelves/>
    <footer className="editorial-footer"><Radio size={15}/>{t('প্রকাশকের নাম ও মূল সংবাদের লিংক সবসময় দেওয়া হয়।','Every story credits and links to its publisher.')}</footer>
  </>;
}
