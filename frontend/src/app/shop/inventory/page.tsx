'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowLeft, Backpack, Coins, Gift, Loader2, Snowflake } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch, fetchMe } from '@/lib/api-client';
import { invalidateApi } from '@/lib/api-cache';
import { useAuthStore } from '@/lib/auth-store';
import AppShell from '@/components/AppShell';
import { Skeleton } from '@/components/ui/skeleton';
import { cn, formatCompact } from '@/lib/utils';

type InventoryData = {
  coins: number; freeze_count: number;
  items: { id: number; slug: string; name: string; category: string; quantity: number; equipped: boolean; is_equippable: boolean }[];
  history: { item_name: string; coins_spent: number; quantity: number; created_at: string }[];
  freeze_logs: { created_at: string; streak_saved: number }[];
};

export default function InventoryPage() {
  const { access } = useAuthStore();
  const [data, setData] = useState<InventoryData | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = () => apiFetch<InventoryData>('/api/shop/inventory/').then(setData)
    .catch((e) => toast.error(e instanceof Error ? e.message : "Yuklashda xatolik yuz berdi"));
  useEffect(() => { if (access) load(); }, [access]); // eslint-disable-line react-hooks/exhaustive-deps

  async function toggleEquip(slug: string, equipped: boolean, name: string) {
    setBusy(slug);
    try {
      await apiFetch(`/api/shop/${equipped ? 'unequip' : 'equip'}/${slug}/`, { method: 'POST' });
      toast.success(equipped ? `${name} yechildi` : `${name} taqildi`);
      await load();
      // Taqilgan bezak qobiqdagi avatarga ham ta'sir qiladi — profilni yangilaymiz.
      useAuthStore.setState({ user: await fetchMe() });
      invalidateApi();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setBusy(null);
    }
  }

  const date = (v: string) => new Date(v).toLocaleDateString('uz-UZ');
  const TINTS = ['bg-butter', 'bg-mint', 'bg-peach', 'bg-lilac'];

  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="page-shell flex-1 p-4 pb-28 sm:p-6">
        <div className="mx-auto max-w-6xl space-y-5">
          <div className="flex items-center justify-between gap-3">
            <Link href="/shop" aria-label="Orqaga" className="flex size-12 items-center justify-center rounded-full bg-[var(--surface-card)]">
              <ArrowLeft className="size-5" />
            </Link>
            <Link href="/shop" className="rounded-full bg-ink px-4 py-3 text-[13px] font-bold text-white">Do&apos;konga</Link>
          </div>
          <div>
            <h1 className="ps-display text-[2rem]">Inventar</h1>
            <p className="mt-1 text-sm text-[var(--text-muted)]">Sotib olingan artefaktlar, streak muzlatishlar va xarid tarixi.</p>
          </div>

          {!data && (
            <div className="grid gap-3 sm:grid-cols-3">
              {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-24 rounded-3xl" />)}
            </div>
          )}

          {data && (
            <div className="grid items-start gap-5 xl:grid-cols-2">
              <div className="min-w-0 space-y-4">
                <div className="grid grid-cols-3 gap-2.5">
                  {[
                    { value: formatCompact(data.coins), label: 'tanga', tint: 'bg-butter' },
                    { value: data.freeze_count, label: 'muzlatish', tint: 'bg-mint' },
                    { value: data.items.length, label: 'artefakt', tint: 'bg-lilac' },
                  ].map((x) => (
                    <div key={x.label} className={cn('rounded-3xl p-3 text-center', x.tint)}>
                      <p className="ps-num text-2xl">{x.value}</p>
                      <p className="text-xs text-[var(--text-secondary)]">{x.label}</p>
                    </div>
                  ))}
                </div>

                {data.items.length === 0 ? (
                  <div className="ps-card p-8 text-center">
                    <Backpack className="mx-auto mb-2 size-8 text-[var(--text-muted)]" />
                    <p className="text-sm text-[var(--text-muted)]">Hali hech narsa sotib olinmagan.</p>
                    <Link href="/shop" className="mt-3 inline-block rounded-full bg-ink px-4 py-2 text-xs font-bold text-white">Do&apos;konni ochish</Link>
                  </div>
                ) : (
                  <div className="grid grid-cols-2 gap-2.5">
                    {data.items.map((i, n) => (
                      <div key={i.id} className={cn('flex flex-col rounded-3xl p-4', TINTS[n % TINTS.length])}>
                        <Backpack className="size-5" />
                        <p className="mt-3 text-sm font-bold leading-snug">{i.name}</p>
                        <p className="text-xs text-[var(--text-secondary)]">
                          {i.quantity > 1 ? `${i.quantity} ta` : i.equipped ? 'Hozir ishlatilmoqda' : 'Egalik qilinadi'}
                        </p>
                        {i.is_equippable && (
                          <button
                            type="button"
                            disabled={busy === i.slug}
                            onClick={() => toggleEquip(i.slug, i.equipped, i.name)}
                            className={cn(
                              'mt-3 flex min-h-9 w-full cursor-pointer items-center justify-center gap-1.5 rounded-full text-xs font-bold',
                              i.equipped ? 'bg-ink text-white' : 'bg-white/70 dark:bg-white/10',
                            )}
                          >
                            {busy === i.slug && <Loader2 className="size-3.5 animate-spin" />}
                            {i.equipped ? 'Yechish' : 'Taqish'}
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="min-w-0 space-y-4">
                <section className="ps-card p-4">
                  <h2 className="text-[15px] font-bold">Xarid tarixi</h2>
                  {data.history.length === 0 && <p className="py-4 text-sm text-[var(--text-muted)]">Hali xarid qilinmagan.</p>}
                  <div className="divide-y divide-[var(--border-card)]">
                    {data.history.map((h, i) => (
                      <div key={i} className="flex items-center gap-3 py-3">
                        <span className="flex size-11 shrink-0 items-center justify-center rounded-2xl bg-soft">
                          <Gift className="size-5" />
                        </span>
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm font-bold">{h.item_name}</p>
                          <p className="text-xs text-[var(--text-muted)]">{date(h.created_at)}</p>
                        </div>
                        <span className="flex shrink-0 items-center gap-1 text-sm font-bold text-coral-ink">
                          −{h.coins_spent} <Coins className="size-3.5" />
                        </span>
                      </div>
                    ))}
                  </div>
                </section>

                {data.freeze_logs.map((f, i) => (
                  <p key={i} className="flex items-center gap-3 rounded-3xl bg-mint p-4 text-[13px]">
                    <Snowflake className="size-5 shrink-0" />
                    <span><b>{date(f.created_at)}</b> — muzlatish {f.streak_saved} kunlik streakni saqlab qoldi</span>
                  </p>
                ))}
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
