'use client';

import Link from 'next/link';
import { useAuthStore } from '@/lib/auth-store';
import { apiFetch } from '@/lib/api-client';
import { toast } from 'sonner';
import { useState } from 'react';
import { useParams, useSearchParams } from 'next/navigation';
import { ArrowLeft, Award, MapPin, Swords } from 'lucide-react';
import AppShell from '@/components/AppShell';
import CosmeticAvatar from '@/components/student/CosmeticAvatar';
import KnowledgeTree from '@/components/student/KnowledgeTree';
import { useApiQuery } from '@/lib/api-cache';
import type { Cosmetics } from '@/lib/auth-store';
import { cn, formatCompact } from '@/lib/utils';

type PublicProfile = {
  followers_count: number; is_following: boolean;
  id: number; username: string; first_name: string; last_name: string;
  avatar_url: string | null; cosmetics: Cosmetics; is_me: boolean; is_premium: boolean;
  level: number; xp: number; next_level_xp: number; streak: number; elo_rating: number;
  league_info: { name: string; badge: string } | null;
  region: string | null; exam_track: string; target_university: string; target_subject: string | null;
  joined_at: string;
  tests_total: number; tests_avg: number; tests_best: number;
  battles_total: number; battles_won: number;
  badges: { name: string; description: string; rarity: string }[];
};

/* Boshqa o'quvchining ochiq profili (reyting va lentadan ochiladi). */
export default function PublicProfilePage() {
  const { id } = useParams<{ id: string }>();
  const myId = useAuthStore((s) => s.user?.id);
  // ?by=user — lenta postlari profil emas, foydalanuvchi id'sini beradi.
  const byUser = useSearchParams().get('by') === 'user';
  const { data: p, loading, error, refresh } = useApiQuery<PublicProfile>(id ? `/api/auth/users/${id}/${byUser ? '?by=user' : ''}` : null);

  const [saving, setSaving] = useState(false);
  async function toggleFollow() {
    if (!p) return;
    setSaving(true);
    try {
      await apiFetch(`/api/auth/users/${p.id}/follow/`, { method: p.is_following ? 'DELETE' : 'POST' });
      await refresh();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Xatolik yuz berdi');
    } finally {
      setSaving(false);
    }
  }

  const name = p ? `${p.first_name || p.username} ${p.last_name || ''}`.trim() : '';
  const pct = p && p.next_level_xp > 0 ? Math.min(100, Math.round((p.xp / p.next_level_xp) * 100)) : 0;
  const winRate = p && p.battles_total ? Math.round((p.battles_won / p.battles_total) * 100) : 0;

  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="page-shell flex-1 p-4 pb-28 sm:p-6">
        <div className="mx-auto w-full max-w-6xl space-y-5">
          <Link href="/leaderboard" aria-label="Reytingga qaytish" className="flex size-12 items-center justify-center rounded-full bg-[var(--surface-card)]">
            <ArrowLeft className="size-5" />
          </Link>

          {loading && !p && <div className="ps-card h-64 animate-pulse" />}
          {error && !p && (
            <div className="ps-card p-8 text-center text-sm font-semibold text-[var(--text-muted)]">
              Foydalanuvchi topilmadi.
            </div>
          )}

          {p && (
            <div className="grid items-start gap-5 xl:grid-cols-2">
              <div className="min-w-0 space-y-3">
                <section className="rounded-[32px] bg-mint p-5 text-center sm:p-6">
                  <div className="mx-auto size-24">
                    <CosmeticAvatar className="size-full border-4 border-white/80" src={p.avatar_url} name={name} cosmetics={p.cosmetics} fallbackClassName="text-3xl font-bold" />
                  </div>
                  <h1 data-no-translit className="ps-display mt-3 truncate text-2xl">{name}</h1>
                  <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
                    @{p.username} · {p.level}-daraja{p.league_info ? ` · ${p.league_info.name}` : ''}
                  </p>
                  {(p.is_premium || p.region) && (
                    <div className="mt-2 flex flex-wrap justify-center gap-2 text-xs font-bold">
                      {p.is_premium && <span className="rounded-full bg-ink px-3 py-1 text-white">PRO</span>}
                      {p.region && <span className="flex items-center gap-1 rounded-full bg-[var(--surface-card)] px-3 py-1"><MapPin className="size-3.5" /> {p.region}</span>}
                    </div>
                  )}
                  <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/70 dark:bg-white/10">
                    <div className="h-full rounded-full bg-ink" style={{ width: `${pct}%` }} />
                  </div>
                  <p className="mt-1.5 text-xs text-[var(--text-secondary)]">{p.level + 1}-darajagacha {pct}% · {p.followers_count} kuzatuvchi</p>
                  {p.id !== myId && (
                    <div className="mt-4 flex flex-wrap justify-center gap-2">
                      <Link href={`/battles?challenge=${p.id}`} className="inline-flex items-center gap-2 rounded-full bg-ink px-5 py-3 text-sm font-bold text-white">
                        <Swords className="size-4" /> Duelga chaqirish
                      </Link>
                      <button type="button" onClick={toggleFollow} disabled={saving} aria-pressed={p.is_following} className="cursor-pointer rounded-full bg-[var(--surface-card)] px-5 py-3 text-sm font-bold disabled:opacity-60">
                        {p.is_following ? 'Kuzatilmoqda' : 'Kuzatish'}
                      </button>
                    </div>
                  )}
                </section>

                <section className="grid grid-cols-2 gap-2.5">
                  {[
                    { label: 'XP', value: formatCompact(p.xp), tint: 'bg-lilac' },
                    { label: 'testlar', value: p.tests_total, tint: 'bg-butter' },
                    { label: "o'rtacha ball", value: `${p.tests_avg}%`, tint: 'bg-peach' },
                    { label: "arena g'alabasi", value: p.battles_total ? `${winRate}%` : '—', tint: 'bg-[var(--surface-card)]' },
                  ].map((x) => (
                    <div key={x.label} className={cn('rounded-3xl p-3 text-center', x.tint)}>
                      <p className="ps-num text-2xl">{x.value}</p>
                      <p className="text-xs text-[var(--text-secondary)]">{x.label}</p>
                    </div>
                  ))}
                </section>

                <section className="ps-card p-5">
                  <p className="text-[15px] font-bold">Bilim daraxti</p>
                  <KnowledgeTree level={p.level} xpProgress={pct} streak={p.streak} badges={p.badges.length} />
                </section>
              </div>

              <div className="min-w-0 space-y-4">
                <section className="ps-card p-4 text-sm">
                  <p className="mb-1 text-[15px] font-bold">Ma&apos;lumot</p>
                  <div className="divide-y divide-[var(--border-card)]">
                    <Row label="Seriya" value={`${p.streak} kun`} />
                    <Row label="Eng yuqori ball" value={`${p.tests_best}%`} />
                    <Row label="Reyting (ELO)" value={p.elo_rating} />
                    <Row label="Duellar" value={`${p.battles_won} / ${p.battles_total} g'alaba`} />
                    {p.target_subject && <Row label="Asosiy fan" value={p.target_subject} />}
                    {p.target_university && <Row label="Maqsad OTM" value={p.target_university} />}
                    <Row label="Qo'shilgan" value={new Date(p.joined_at).toLocaleDateString('uz-UZ')} />
                  </div>
                </section>

                <section className="space-y-2.5">
                  <p className="text-[15px] font-bold">Nishonlar · {p.badges.length}</p>
                  {p.badges.length === 0 ? (
                    <p className="ps-card p-4 text-[13px] text-[var(--text-muted)]">Hali nishon yo&apos;q.</p>
                  ) : (
                    <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                      {p.badges.map((x, i) => (
                        <div key={x.name} title={x.description} className={cn('flex flex-col items-center gap-2 rounded-3xl p-3 text-center', ['bg-butter', 'bg-mint', 'bg-lilac', 'bg-peach'][i % 4])}>
                          <Award className="size-5" />
                          <p className="text-[11px] font-bold leading-tight">{x.name}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3 py-2.5">
      <span className="text-[var(--text-muted)]">{label}</span>
      <span className="truncate font-bold">{value}</span>
    </div>
  );
}
