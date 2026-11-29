import {StrictMode} from 'react';
import {createRoot} from 'react-dom/client';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {BrowserRouter, Link, NavLink, Route, Routes, useLocation} from 'react-router-dom';
import {AudioLines, BookOpen, Compass, House, Newspaper, Radio, Settings, SlidersHorizontal} from 'lucide-react';
import {lazy,Suspense,useEffect} from 'react';
import Home from './Home';
import {BrandMark,State} from './components';
import {useApplyPreferences,useLanguage} from './i18n';
import '@fontsource-variable/noto-sans-bengali/wght.css';
import '@fontsource-variable/noto-serif-bengali/wght.css';
import './styles.css';
import './stories.css';
import './library.css';
import {MiniPlayer,PlayerHost} from './PlayerHost';
import './player.css';
import './settings.css';

const Discover=lazy(()=>import('./Discover'));
const Reader=lazy(()=>import('./Reader'));
const Newspapers=lazy(()=>import('./Newspapers'));
const NewspaperDetail=lazy(()=>import('./Newspapers').then(m=>({default:m.NewspaperDetail})));
const Edition=lazy(()=>import('./Edition'));
const Library=lazy(()=>import('./Library'));
const Player=lazy(()=>import('./Player'));
const SettingsPage=lazy(()=>import('./Settings'));
const Voices=lazy(()=>import('./Voices'));
const SystemPage=lazy(()=>import('./System'));

const client=new QueryClient({defaultOptions:{queries:{staleTime:30_000,retry:false}}});
function App(){
  useApplyPreferences();
  const {t}=useLanguage();
  const {pathname}=useLocation();
  useEffect(()=>{window.scrollTo(0,0);},[pathname]);
  const links=[{to:'/',label:t('হোম','Home'),icon:House,mobile:true},{to:'/discover',label:t('খুঁজুন','Discover'),icon:Compass,mobile:true},{to:'/newspapers',label:t('সংবাদপত্র','Newspapers'),icon:Newspaper},{to:'/library',label:t('লাইব্রেরি','Library'),icon:BookOpen,mobile:true},{to:'/voices',label:t('কণ্ঠ','Voices'),icon:AudioLines},{to:'/settings',label:t('সেটিংস','Settings'),icon:Settings,mobile:true}];
  return <div className="app-shell">
    <a className="skip" href="#main">{t('মূল বিষয়বস্তুতে যান','Skip to content')}</a>
    <aside className="sidebar"><Link className="brand" to="/"><BrandMark/><span><strong lang="bn">শ্রুতি</strong><small>SHRUTI</small></span></Link>
      <p className="nav-caption">{t('আপনার সংবাদপত্র','YOUR NEWS DESK')}</p><nav aria-label={t('প্রধান নেভিগেশন','Main navigation')}>{links.map(({to,label,icon:Icon})=><NavLink to={to} end={to==='/'} key={to}><Icon size={19}/>{label}</NavLink>)}</nav>
      <div className="sidebar-bottom"><NavLink to="/system"><SlidersHorizontal size={16}/>{t('সিস্টেমের অবস্থা','System status')}</NavLink><span><Radio size={14}/>{t('লোকাল সংস্করণ','LOCAL EDITION')}</span></div>
    </aside>
    <div className="mobile-header"><Link className="brand" to="/"><BrandMark/><strong lang="bn">শ্রুতি</strong></Link><Link to="/newspapers" className="icon-button" aria-label={t('সংবাদপত্র','Newspapers')}><Newspaper size={21}/></Link></div>
    <main id="main" tabIndex={-1} className="content"><Suspense fallback={<State kind="loading"/>}><Routes><Route path="/" element={<Home/>}/><Route path="/discover" element={<Discover/>}/><Route path="/newspapers" element={<Newspapers/>}/><Route path="/newspapers/:slug" element={<NewspaperDetail/>}/><Route path="/article/:id" element={<Reader/>}/><Route path="/edition/:time" element={<Edition/>}/><Route path="/library" element={<Library/>}/><Route path="/player" element={<Player/>}/><Route path="/voices" element={<Voices/>}/><Route path="/settings" element={<SettingsPage/>}/><Route path="/system" element={<SystemPage/>}/><Route path="*" element={<State title={t('পাতাটি পাওয়া যায়নি','Page not found')}><Link className="text-link" to="/">{t('হোমে ফিরুন','Back to home')}</Link></State>}/></Routes></Suspense></main>
    <PlayerHost/><MiniPlayer/>
    <nav className="mobile-nav" aria-label={t('মোবাইল নেভিগেশন','Mobile navigation')}>{links.filter(l=>l.mobile).map(({to,label,icon:Icon})=><NavLink key={to} to={to} end={to==='/'}><Icon size={20}/>{label}</NavLink>)}</nav>
  </div>;
}

createRoot(document.getElementById('root')!).render(<StrictMode><QueryClientProvider client={client}><BrowserRouter><App/></BrowserRouter></QueryClientProvider></StrictMode>);
