'use client';

import Link from 'next/link';
import { useParams, useSearchParams } from 'next/navigation';
import { ArrowLeft, Award, Flame, GraduationCap, MapPin, Swords, Target, Trophy, Zap } from 'lucide-react';
import AppShell from '@/components/AppShell';
import CosmeticAvatar from '@/components/student/CosmeticAvatar';
import KnowledgeTree from '@/components/student/KnowledgeTree';
import { useApiQuery } from '@/lib/api-cache';
import type { Cosmetics } from '@/lib/auth-store';
import { cn, formatCompact } from '@/lib/utils';

type PublicProfile = {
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
  // ?by=user — lenta postlari profil emas, foydalanuvchi id'sini beradi.
  const byUser = useSearchParams().get('by') === 'user';
  const { data: p, loading, error } = useApiQuery<PublicProfile>(id ? `/api/auth/users/${id}/${byUser ? '?by=user' : ''}` : null);

  const name = p ? `${p.first_name || p.username} ${p.last_name || ''}`.trim() : '';
  const pct = p && p.next_level_xp > 0 ? Math.min(100, Math.round((p.xp / p.next_level_xp) * 100)) : 0;
  const winRate = p && p.battles_total ? Math.round((p.battles_won / p.battles_total) * 100) : 0;

  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="page-shell flex-1 p-4 pb-28 sm:p-6">
        <div className="mx-auto w-full max-w-3xl space-y-4">
          <Link href="/leaderboard" className="ps-chip"><ArrowLeft className="size-3.5" /> Reyting</Link>

          {loading && !p && <div className="ps-card h-64 animate-pulse !rounded-hero" />}
          {error && !p && (
            <div className="ps-card !rounded-hero p-8 text-center text-[14px] font-semibold text-[var(--text-muted)]">
              Foydalanuvchi topilmadi.
            </div>
          )}

          {p && (
            <>
              {/* Sarlavha: avatar, ism, liga */}
              <section className="ps-card relative overflow-hidden !rounded-hero p-6 sm:p-8">
                <span aria-hidden className="pointer-events-none absolute -right-16 -top-16 size-48 rounded-full bg-[var(--ps-purple)] opacity-10" />
                <div className="relative flex flex-col items-center gap-4 text-center sm:flex-row sm:text-left">
                  <div className="size-24 shrink-0">
                    <CosmeticAvatar className="size-full border border-border" src={p.avatar_url} name={name} cosmetics={p.cosmetics} fallbackClassName="text-3xl font-bold" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <h1 data-no-translit className="ps-display truncate text-[28px] sm:text-[34px]">{name}</h1>
                    <p className="text-[13px] text-[var(--text-muted)]">@{p.username}</p>
                    <div className="mt-3 flex flex-wrap justify-center gap-2 sm:justify-start">
                      <span className="ps-chip"><Zap className="size-3.5 text-[var(--ps-orange)]" /> {p.level}-daraja</span>
                      {p.league_info && <span className="ps-chip"><Trophy className="size-3.5 text-[var(--ps-purple)]" /> {p.league_info.name}</span>}
                      {p.is_premium && <span className="ps-chip">PRO</span>}
                      {p.region && <span className="ps-chip"><MapPin className="size-3.5 text-[var(--ps-coral)]" /> {p.region}</span>}
                    </div>
                  </div>
                </div>
                <div className="relative mt-6">
                  <div className="flex justify-between text-[12px] font-semibold text-[var(--text-muted)]">
                    <span>{formatCompact(p.xp)} XP</span><span>{p.level + 1}-darajagacha {pct}%</span>
                  </div>
                  <div className="mt-1.5 h-2.5 overflow-hidden rounded-full bg-[var(--ds-track)]">
                    <div className="h-full rounded-full bg-[var(--ps-green)]" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              </section>

              {/* Asosiy ko'rsatkichlar */}
              <section className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {[
                  { icon: Flame, label: 'Seriya', value: `${p.streak} kun`, tone: 'text-[var(--ps-orange)]' },
                  { icon: Target, label: 'Testlar', value: p.tests_total, tone: 'text-[var(--ps-green)]' },
                  { icon: GraduationCap, label: "O'rtacha ball", value: `${p.tests_avg}%`, tone: 'text-[var(--ps-purple)]' },
                  { icon: Swords, label: 'Arena g‘alabasi', value: p.battles_total ? `${winRate}%` : '—', tone: 'text-[var(--ps-coral)]' },
                ].map((s) => (
                  <div key={s.label} className="ps-card !rounded-card p-4">
                    <s.icon className={cn('size-5', s.tone)} />
                    <p className="ps-num mt-2 text-[26px] leading-none">{s.value}</p>
                    <p className="mt-1 text-[12px] font-semibold text-[var(--text-muted)]">{s.label}</p>
                  </div>
                ))}
              </section>

              <section className="grid gap-4 sm:grid-cols-2">
                <div className="ps-card !rounded-hero p-5">
                  <p className="ps-eyebrow text-[var(--text-muted)]">Bilim daraxti</p>
                  <KnowledgeTree level={p.level} xpProgress={pct} streak={p.streak} badges={p.badges.length} />
                </div>
                <div className="ps-card space-y-3 !rounded-hero p-5 text-[13.5px]">
                  <p className="ps-eyebrow text-[var(--text-muted)]">Ma&apos;lumot</p>
                  <Row label="Eng yuqori ball" value={`${p.tests_best}%`} />
                  <Row label="Reyting (ELO)" value={p.elo_rating} />
                  <Row label="Duellar" value={`${p.battles_won} / ${p.battles_total} g‘alaba`} />
                  {p.target_subject && <Row label="Asosiy fan" value={p.target_subject} />}
                  {p.target_university && <Row label="Maqsad OTM" value={p.target_university} />}
                  <Row label="Qo'shilgan" value={new Date(p.joined_at).toLocaleDateString('uz-UZ')} />
                </div>
              </section>

              <section className="ps-card !rounded-hero p-5 sm:p-6">
                <p className="ps-eyebrow text-[var(--text-muted)]">Nishonlar · {p.badges.length}</p>
                {p.badges.length === 0 ? (
                  <p className="mt-3 text-[13px] text-[var(--text-muted)]">Hali nishon yo&apos;q.</p>
                ) : (
                  <div className="mt-3 grid gap-2 sm:grid-cols-2">
                    {p.badges.map((b) => (
                      <div key={b.name} className="flex items-start gap-3 rounded-2xl bg-[var(--ps-neutral)] p-3">
                        <Award className="mt-0.5 size-5 shrink-0 text-[var(--ps-orange)]" />
                        <div className="min-w-0">
                          <p className="truncate text-[13.5px] font-bold">{b.name}</p>
                          <p className="text-[12px] text-[var(--text-muted)]">{b.description}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </>
          )}
        </div>
      </main>
    </div>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <span className="text-[var(--text-muted)]">{label}</span>
      <span className="truncate font-bold">{value}</span>
    </div>
  );
}
