'use client';

import React, { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Flame, Bell, Search } from 'lucide-react';
import { useTransliterate } from '@/lib/transliterate';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { BrandLockup } from '@/components/BrandMark';
import NotificationsPanel from '@/components/NotificationsPanel';
import { Initials } from '@/components/design/kit';
import { cn } from '@/lib/utils';

/* Route → page title shown at the left of the topbar (longest prefix wins). */
const PAGE_TITLES: [string, string][] = [
  ['/dashboard', 'Bosh sahifa'],
  ['/dashboard/diagnostic', 'Diagnostika'],
  ['/progress', 'Statistika'],
  ['/analytics', 'Statistika'],
  ['/tests', 'Sinovlar'],
  ['/tests/history', 'Testlar tarixi'],
  ['/tests/revision', 'Xatolar daftari'],
  ['/tests/mock', 'Mock imtihon'],
  ['/study', "O'qish maydoni"],
  ['/flashcards', 'Flashcards'],
  ['/feed', 'Lenta'],
  ['/reels', 'Reels'],
  ['/battles', 'Arena'],
  ['/leaderboard', 'Reyting'],
  ['/u', "O'quvchi profili"],
  ['/profile', 'Profil'],
  ['/shop', "Do'kon"],
  ['/shop/inventory', 'Inventar'],
  ['/premium', 'Premium'],
  ['/mentor', 'AI Mentor'],
  ['/sprint', 'Mashq markazi'],
  ['/review', "Tekshirish navbati"],
  ['/library', 'Kutubxona'],
  ['/games', "O'yinlar"],
  ['/learning', "O'quv yo'li"],
];

function titleFor(pathname: string | null) {
  if (!pathname) return '';
  let best = '';
  let title = '';
  for (const [prefix, label] of PAGE_TITLES) {
    if ((pathname === prefix || pathname.startsWith(prefix + '/')) && prefix.length > best.length) {
      best = prefix;
      title = label;
    }
  }
  return title;
}

interface ModernTopbarProps {
  /** Eski burger tugmasi uchun edi — endi ishlatilmaydi (mobilda pastki tab bar bor). */
  onMenuClick?: () => void;
  user?: {
    username: string;
    first_name?: string;
    last_name?: string;
    avatar_url?: string | null;
    streak?: number;
    coins?: number;
    elo_rating?: number;
    freeze_count?: number;
  } | null;
  unreadCount?: number;
  onNotificationsClick?: () => void;
  notificationsHref?: string;
  onSearchClick?: () => void;
  onStreakClick?: () => void;
  className?: string;
  /** Extra controls rendered after the title (e.g. "stop impersonation"). */
  leftSlot?: React.ReactNode;
}

export default function ModernTopbar({
  user,
  unreadCount = 0,
  onNotificationsClick,
  notificationsHref,
  onSearchClick,
  onStreakClick,
  className,
  leftSlot,
}: ModernTopbarProps) {
  const { t } = useTransliterate();
  const pathname = usePathname();
  const title = titleFor(pathname);
  // Sahifa tepasida header shaffof; ozgina pastga aylantirilganda fon silliq paydo bo'ladi.
  const [scrolled, setScrolled] = useState(false);
  // Bildirishnomalar paneli shu sahifaning o'zida ochiladi (dashboard'ga o'tib ketmaydi).
  const [notifOpen, setNotifOpen] = useState(false);
  const [unreadLocal, setUnreadLocal] = useState<number | null>(null);
  const closeNotif = useCallback(() => setNotifOpen(false), []);
  const unread = unreadLocal ?? unreadCount;
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const search = onSearchClick ?? (() => document.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', ctrlKey: true })));

  const bellInner = (
    <>
      <Bell className="size-5" strokeWidth={2.2} />
      {unread > 0 && (
        <span className="absolute top-2 right-2 size-2.5 rounded-full bg-coral ring-2 ring-card" />
      )}
    </>
  );
  const circle = 'flex size-10 shrink-0 items-center justify-center rounded-full bg-card text-foreground cursor-pointer lg:size-12';
  const bellCls = `relative ${circle}`;

  return (
    <header
      data-scrolled={scrolled ? 'true' : 'false'}
      className={cn('ds-topbar sticky top-0 z-20 flex w-full items-center justify-between gap-2 lg:gap-3', className)}
    >
      {/* Left: brand (mobile) + page title (desktop) */}
      <div className="flex min-w-0 items-center gap-2.5">
        <Link href="/dashboard" className="flex min-w-0 lg:hidden">
          <BrandLockup size={38} className="max-[359px]:[&>span:last-child]:hidden" />
        </Link>
        {title && <p className="font-heading hidden truncate text-[15px] font-bold text-muted-foreground lg:block">{t(title)}</p>}
        {leftSlot}
      </div>

      {/* Right: search · streak · bell · avatar */}
      <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
        <button
          type="button"
          onClick={search}
          className="hidden h-12 w-64 cursor-pointer items-center gap-2.5 rounded-full bg-card px-[18px] text-sm text-muted-foreground md:flex xl:w-80"
        >
          <Search className="size-[18px] shrink-0" strokeWidth={2.2} />
          <span className="truncate">{t('Dars, test, odamlarni qidirish…')}</span>
          <kbd className="ml-auto rounded-md bg-soft px-1.5 py-0.5 text-[11px] font-bold">⌘K</kbd>
        </button>
        <button type="button" onClick={search} className={cn(circle, 'md:hidden')} aria-label={t('Qidirish')}>
          <Search className="size-5" strokeWidth={2.2} />
        </button>

        {user && (
          <>
            <Tooltip>
              <TooltipTrigger asChild>
                <button
                  type="button"
                  onClick={onStreakClick}
                  className="flex h-10 cursor-pointer items-center gap-1.5 rounded-full bg-butter px-3 text-[13px] font-bold text-foreground lg:h-12 lg:px-3.5 lg:text-sm"
                >
                  <Flame className="size-4 fill-gold text-gold lg:size-[18px]" />
                  <span className="tabular-nums">{user.streak || 0}</span>
                  <span className="hidden sm:inline">{t('kunlik seriya')}</span>
                </button>
              </TooltipTrigger>
              <TooltipContent className="text-xs font-medium">
                {user.streak || 0} kunlik uzluksiz seriya
                {typeof user.freeze_count === 'number' ? ` · ${user.freeze_count} ta muzlatish` : ''}
              </TooltipContent>
            </Tooltip>

            {onNotificationsClick ? (
              <button type="button" onClick={onNotificationsClick} className={bellCls} aria-label={t('Bildirishnomalar')}>
                {bellInner}
              </button>
            ) : notificationsHref ? (
              <Link href={notificationsHref} className={bellCls} aria-label={t('Bildirishnomalar')}>
                {bellInner}
              </Link>
            ) : (
              <button type="button" onClick={() => setNotifOpen((v) => !v)} className={bellCls} aria-label={t('Bildirishnomalar')}>
                {bellInner}
              </button>
            )}

            <Link href="/profile" aria-label={t('Profil')} className="flex shrink-0 rounded-full border-[3px] border-card">
              <Initials name={`${user.first_name || user.username} ${user.last_name || ''}`} src={user.avatar_url} size={36} className="!bg-butter !text-foreground lg:!size-[42px]" />
            </Link>
          </>
        )}
      </div>
      {!onNotificationsClick && !notificationsHref && (
        <NotificationsPanel open={notifOpen} onClose={closeNotif} onUnreadChange={setUnreadLocal} />
      )}
    </header>
  );
}
