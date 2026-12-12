'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Coins, Crown, Shield, Palette, User, Award, Sparkles,
  CheckCircle2, Loader2, PackageOpen, ArrowLeft, type LucideIcon,
} from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch, fetchMe } from '@/lib/api-client';
import { invalidateApi } from '@/lib/api-cache';
import { useAuthStore } from '@/lib/auth-store';
import AppShell from '@/components/AppShell';
import Reveal from '@/components/motion/Reveal';
import { Skeleton } from '@/components/ui/skeleton';
import { cn, formatCompact } from '@/lib/utils';

type Item = {
  id: number; slug: string; name: string; category: string; category_display: string;
  price_coins: number; rarity: string; is_consumable: boolean; is_equippable: boolean;
  owned: boolean; owned_qty: number; equipped: boolean; affordable: boolean;
  description?: string;
};

type ShopData = { coins: number; categories: Record<string, Item[]> };

const RARITY: Record<string, { label: string; tint: string }> = {
  common: { label: 'Oddiy', tint: 'bg-[var(--surface-card)]' },
  rare: { label: 'Noyob', tint: 'bg-mint' },
  epic: { label: 'Epik', tint: 'bg-butter' },
  legendary: { label: 'Afsonaviy', tint: 'bg-lilac' },
};

const PILL = 'flex min-h-9 cursor-pointer items-center justify-center gap-1.5 rounded-full px-4 text-xs font-bold';

function categoryIcon(cat: string): LucideIcon {
  const c = cat.toLowerCase();
  if (c.includes('unvon')) return Crown;
  if (c.includes('ramka') || c.includes('himoya') || c.includes('muzlatish') || c.includes('qalqon')) return Shield;
  if (c.includes('mavzu') || c.includes('tema')) return Palette;
  if (c.includes('avatar')) return User;
  if (c.includes('nishon')) return Award;
  return Sparkles;
}

export default function ShopPage() {
  const { access } = useAuthStore();
  const [data, setData] = useState<ShopData | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<string | null>(null);

  const load = () => apiFetch<ShopData>('/api/shop/').then((d) => {
    setData(d);
    /* Birinchi ko'rinadigan bo'lim — foydalanuvchi HALI SOTIB OLA OLADIGAN yoki
       allaqachon egasi bo'lgan narsa bor kategoriya. Aks holda eng arzon kategoriya
       birinchi ko'rsatiladi (odatda katalog tartibidagi eng qimmat "consumable" emas) —
       aks holda yangi foydalanuvchi ikkita "Tanga yetarli emas" tugmasidan boshqa
       hech narsa ko'rmaydi. */
    const cats = Object.keys(d.categories);
    const affordableCat = cats.find((cat) => d.categories[cat].some((i) => i.affordable || i.owned));
    const cheapestCat = [...cats].sort((a, b) => {
      const minA = Math.min(...d.categories[a].map((i) => i.price_coins));
      const minB = Math.min(...d.categories[b].map((i) => i.price_coins));
      return minA - minB;
    })[0];
    setActiveTab((prev) => prev ?? affordableCat ?? cheapestCat ?? cats[0] ?? null);
  }).catch((e) => toast.error(e instanceof Error ? e.message : "Yuklashda xatolik yuz berdi"));
  useEffect(() => { if (access) load(); }, [access]); // eslint-disable-line react-hooks/exhaustive-deps

  async function act(slug: string, action: 'buy' | 'equip' | 'unequip', name: string) {
    setBusy(slug);
    try {
      const res = await apiFetch<{ ok: boolean; error?: string }>(`/api/shop/${action}/${slug}/`, { method: 'POST' });
      if (!res.ok) {
        toast.error(res.error || 'Xatolik');
      } else {
        toast.success(action === 'buy' ? `${name} sotib olindi` : action === 'equip' ? `${name} taqildi` : `${name} yechildi`);
      }
      await load();
      /* Tanga balansi, avatar va ramka butun qobiqda (sidebar, tab-bar) ko'rinadi —
         sotib olish yoki taqishdan keyin ular darhol yangilanishi kerak, aks holda
         o'zgarish faqat sahifa qayta yuklanganda sezilardi. */
      if (res && 'profile' in res && res.profile) {
        useAuthStore.getState().setUser(res.profile as any);
      } else {
        const me = await fetchMe();
        useAuthStore.getState().setUser(me);
      }
      invalidateApi();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setBusy(null);
    }
  }

  const categories = data ? Object.keys(data.categories) : [];
  const items = activeTab && data ? data.categories[activeTab] || [] : [];
  const nothingAffordable = data && items.length > 0 && !items.some((i) => i.affordable || i.owned);
  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="page-shell flex-1 p-4 pb-28 sm:p-6">
        <div className="mx-auto max-w-6xl space-y-6">
          <div className="flex items-center justify-between gap-3">
            <Link href="/dashboard" aria-label="Orqaga" className="flex size-12 items-center justify-center rounded-full bg-[var(--surface-card)]">
              <ArrowLeft className="size-5" />
            </Link>
            <Link href="/shop/inventory" className="rounded-full bg-[var(--surface-card)] px-4 py-3 text-[13px] font-bold">
              Mening buyumlarim
            </Link>
          </div>
          <div>
            <h1 className="ps-display text-[2rem]">Artefaktlar do&apos;koni</h1>
            <p className="mt-1 text-sm text-[var(--text-muted)]">
              Test va arenada topgan tangalaringizga avatar, ramka, unvon va streak himoyasi oling.
            </p>
          </div>

          <div className="grid items-start gap-5 xl:grid-cols-2">
          <div className="min-w-0 space-y-4">
          <div className="flex items-center justify-between gap-3 rounded-[28px] bg-ink p-5 text-white">
            <div>
              <p className="text-[11px] font-bold uppercase text-butter">Sizdagi tangalar</p>
              <p className="ps-num text-4xl">
                {data ? <span title={data.coins.toLocaleString('uz-UZ')}>{formatCompact(data.coins)}</span> : '—'}
              </p>
            </div>
            <span className="flex size-16 shrink-0 items-center justify-center rounded-full bg-butter text-[var(--text-primary)]">
              <Coins className="size-7" />
            </span>
          </div>

          {nothingAffordable && (
            <div className="rounded-3xl bg-butter p-4">
              <p className="text-[13px] font-semibold leading-relaxed">
                Tanga yetishmayapti. Tanga <strong>test yechganda</strong>, <strong>arenada g&apos;alaba qozonganda</strong> va{' '}
                <strong>mini-o&apos;yinlarda</strong> to&apos;planadi.
              </p>
              <div className="mt-3 flex gap-2">
                <Link href="/tests" className={cn(PILL, 'bg-ink text-white')}>Test yechish</Link>
                <Link href="/battles" className={cn(PILL, 'bg-[var(--surface-card)]')}>Arena</Link>
              </div>
            </div>
          )}

          {categories.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {categories.map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setActiveTab(cat)}
                  className={cn(
                    'cursor-pointer rounded-full px-4 py-2 text-[13px] font-bold transition-colors',
                    activeTab === cat ? 'bg-ink text-white' : 'bg-[var(--surface-card)]',
                  )}
                >
                  {cat} · {data?.categories[cat]?.length ?? 0}
                </button>
              ))}
            </div>
          )}
          </div>

          <div className="min-w-0 space-y-3">
          {!data && (
            <div className="grid grid-cols-2 gap-2.5">
              {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-44 w-full rounded-3xl" />)}
            </div>
          )}

          <div className="grid grid-cols-2 gap-2.5">
            {items.map((item, itemIdx) => {
              const loading = busy === item.slug;
              const isPremiumUnlock = item.slug === 'premium_test_unlock';
              const r = RARITY[item.rarity] || RARITY.common;
              const Icon = isPremiumUnlock ? Crown : categoryIcon(activeTab || item.category_display || item.category);
              return (
                <Reveal key={item.id} index={itemIdx} className="h-full">
                  <div className={cn('flex h-full flex-col rounded-3xl p-3.5 sm:p-4', r.tint)}>
                    <div className="flex items-start justify-between gap-2">
                      <span className="flex size-12 shrink-0 items-center justify-center rounded-2xl bg-white/70 dark:bg-white/10">
                        <Icon className="size-5" />
                      </span>
                      <span className="rounded-full bg-ink px-2.5 py-1 text-[11px] font-bold text-white">
                        {isPremiumUnlock ? 'Bir martalik' : r.label}
                      </span>
                    </div>
                    <h3 className="mt-3 text-sm font-bold leading-snug">{item.name}</h3>
                    {item.description && (
                      <p className="mt-1 line-clamp-2 text-xs leading-snug text-[var(--text-secondary)]">{item.description}</p>
                    )}
                    <div className="mt-2 flex flex-wrap items-center justify-between gap-1">
                      <span className="ps-num text-base">{item.price_coins.toLocaleString('uz-UZ')} tanga</span>
                      {item.owned && (
                        <span className="rounded-full bg-white/70 px-2.5 py-1 text-[11px] font-bold dark:bg-white/10">
                          {item.is_consumable ? `Sizda: ${item.owned_qty}` : 'Sizda bor'}
                        </span>
                      )}
                    </div>

                    <div className="mt-auto pt-3">
                      {item.owned && !item.is_consumable ? (
                        item.is_equippable && (
                          <button
                            type="button"
                            disabled={loading}
                            onClick={() => act(item.slug, item.equipped ? 'unequip' : 'equip', item.name)}
                            className={cn(PILL, 'w-full', item.equipped ? 'bg-ink text-white' : 'bg-[var(--surface-card)]')}
                          >
                            {loading ? <Loader2 className="size-4 animate-spin" /> : item.equipped && <CheckCircle2 className="size-4" />}
                            {item.equipped ? 'Taqilgan' : 'Taqish'}
                          </button>
                        )
                      ) : (
                        <button
                          type="button"
                          disabled={!item.affordable || loading}
                          onClick={() => act(item.slug, 'buy', item.name)}
                          className={cn(PILL, 'w-full', item.affordable ? 'bg-ink text-white' : 'cursor-not-allowed bg-white/60 text-[var(--text-muted)] dark:bg-white/10')}
                        >
                          {loading && <Loader2 className="size-4 animate-spin" />}
                          {loading ? 'Sotib olinmoqda' : !item.affordable ? 'Tanga yetarli emas' : isPremiumUnlock ? '100 tangaga ochish' : item.is_consumable && item.owned ? 'Yana olish' : 'Sotib olish'}
                        </button>
                      )}
                    </div>
                  </div>
                </Reveal>
              );
            })}
          </div>

          {data && items.length === 0 && (
            <div className="flex flex-col items-center gap-3 rounded-card bg-[var(--ps-paper)] p-10 text-center">
              <span className="inline-flex size-14 items-center justify-center rounded-full bg-[var(--ps-neutral)] text-[var(--text-muted)]">
                <PackageOpen className="size-6" />
              </span>
              <p className="text-[13.5px] text-[var(--text-muted)]">Bu bo&apos;limda hozircha mahsulot yo&apos;q.</p>
            </div>
          )}
          </div>
          </div>
        </div>
      </main>
    </div>
  );
}
