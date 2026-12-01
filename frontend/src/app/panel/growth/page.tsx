'use client';

import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import PageHeader from '@/components/panel/PageHeader';
import { cn } from '@/lib/utils';
import { GrowthOverview } from './overview';
import { MarketingSection, type MarketingTab } from './marketing-sections';

/* Growth and marketing analytics in one place (they used to be two pages and two sidebar links).
   "Umumiy" uses analytics/growth.py; the other tabs are the former marketing page. */
const TABS = [
  { key: 'overview', label: 'Umumiy' },
  { key: 'funnels', label: 'Aktivatsiya va voronkalar' },
  { key: 'acquisition', label: 'Manbalar va retention' },
  { key: 'content', label: 'Kontent diagnostikasi' },
] as const;

export default function GrowthPage() {
  const param = useSearchParams().get('tab');
  const tab = TABS.find((t) => t.key === param)?.key ?? 'overview';

  return (
    <div className="space-y-6">
      <PageHeader
        title="O'sish analitikasi"
        description="Faollik, qaytish, voronkalar, trafik manbalari va kontent. Faqat o'quvchilar hisoblanadi."
      />
      <nav className="flex flex-wrap gap-1 border-b border-border" aria-label="O'sish analitikasi bo'limlari">
        {TABS.map((t) => (
          <Link key={t.key} href={t.key === 'overview' ? '/panel/growth' : `/panel/growth?tab=${t.key}`}
            aria-current={tab === t.key ? 'page' : undefined} scroll={false}
            className={cn('-mb-px border-b-2 px-3 py-2 text-sm transition-colors',
              tab === t.key ? 'border-emerald-400 font-medium text-foreground' : 'border-transparent text-muted-foreground hover:text-foreground')}>
            {t.label}
          </Link>
        ))}
      </nav>
      {tab === 'overview' ? <GrowthOverview /> : <MarketingSection key={tab} tab={tab as MarketingTab} />}
    </div>
  );
}
