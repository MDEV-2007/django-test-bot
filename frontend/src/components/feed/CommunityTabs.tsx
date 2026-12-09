'use client';

import Link from 'next/link';
import { BarChart3, LayoutDashboard, Newspaper, Swords, Trophy, Zap, type LucideIcon } from 'lucide-react';
import { useFeatureFlags } from '@/lib/features';
import { cn } from '@/lib/utils';

/* Menyudagi bitta bo'lim ichidagi sahifalar orasidagi o'tish.
   Hamjamiyat = Lenta + Reels + Arena + Reyting; Bosh sahifa = Umumiy + Statistika. */

type Tab = { id: string; href: string; label: string; hint: string; icon: LucideIcon; featureKey?: string };

const COMMUNITY: Tab[] = [
  { id: 'feed', href: '/feed', label: 'Lenta', hint: 'Postlar va natijalar', icon: Newspaper },
  { id: 'reels', href: '/reels', label: 'Reels', hint: 'Tezkor savollar', icon: Zap, featureKey: 'reels' },
  { id: 'battles', href: '/battles', label: 'Arena', hint: '1v1 duellar', icon: Swords, featureKey: 'battles' },
  { id: 'leaderboard', href: '/leaderboard', label: 'Reyting', hint: 'Liderlar ligasi', icon: Trophy },
];

const HOME: Tab[] = [
  { id: 'dashboard', href: '/dashboard', label: 'Umumiy', hint: 'Bosh sahifa', icon: LayoutDashboard },
  { id: 'progress', href: '/progress', label: 'Statistika', hint: 'Batafsil natijalar', icon: BarChart3 },
];

function SectionTabs({ tabs, active, label, className }: { tabs: Tab[]; active: string; label: string; className?: string }) {
  const { isEnabled } = useFeatureFlags();
  const visible = tabs.filter((t) => !t.featureKey || isEnabled(t.featureKey));
  if (visible.length < 2) return null;

  return (
    <nav
      aria-label={label}
      className={cn('flex max-w-full overflow-x-auto no-scrollbar rounded-full bg-[var(--surface-hover,rgba(118,118,128,0.12))] p-1 sm:inline-flex', className)}
    >
      {visible.map((tab) => {
        const isActive = tab.id === active;
        const Icon = tab.icon;
        return (
          <Link
            key={tab.id}
            href={tab.href}
            title={tab.hint}
            aria-current={isActive ? 'page' : undefined}
            className={cn(
              'flex min-h-9 flex-1 shrink-0 items-center justify-center gap-1.5 rounded-full px-3.5 text-[13px] font-bold transition-colors sm:px-4',
              isActive ? 'bg-foreground text-background shadow-sm' : 'text-muted-foreground hover:text-foreground',
            )}
          >
            <Icon className="size-4" />
            {tab.label}
          </Link>
        );
      })}
    </nav>
  );
}

export default function CommunityTabs({ active, className }: { active: 'feed' | 'reels' | 'battles' | 'leaderboard'; className?: string }) {
  return <SectionTabs tabs={COMMUNITY} active={active} label="Hamjamiyat bo'limlari" className={className} />;
}

export function HomeTabs({ active, className }: { active: 'dashboard' | 'progress'; className?: string }) {
  return <SectionTabs tabs={HOME} active={active} label="Bosh sahifa bo'limlari" className={className} />;
}
