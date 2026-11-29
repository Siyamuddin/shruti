import {ArrowLeft} from 'lucide-react';
import {Link,useParams} from 'react-router-dom';
import {useApi,type Today} from './api';
import {PageHeading,State} from './components';
import {useLanguage} from './i18n';
import {StoryGrid} from './stories';
export default function Edition(){const {time}=useParams();const {t}=useLanguage();const q=useApi<Today>('/editions/today');const data=time==='morning'?q.data?.morning:time==='evening'?q.data?.evening:null;const items=data?.articles??data?.items??[];return <><Link className="text-link back-link" to="/"><ArrowLeft size={17}/>{t('হোমে ফিরুন','Back to home')}</Link><PageHeading kicker={t('আজকের সংস্করণ','TODAY’S EDITIONS')} title={time==='morning'?t('আজকের সকালের সংবাদ','This morning’s news'):t('আজকের সন্ধ্যার সংবাদ','This evening’s news')} description={t('প্রকাশকদের খবর এক জায়গায়। অডিও থাকলে আলাদা করে চিহ্নিত আছে।','Publisher stories in one place. Available audio is marked.')}/>{q.isPending?<State kind="loading"/>:q.isError?<State kind="error" retry={()=>void q.refetch()}/>:items.length?<StoryGrid articles={items}/>:<State/>}</>;}
