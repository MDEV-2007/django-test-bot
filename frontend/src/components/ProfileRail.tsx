'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  Flame, Coins, Swords, CheckCircle2, Pencil, Camera, Trash2, Loader2, Check, Copy, Gift, LogOut,
  ChevronRight, Crown, Lock, Sun, Languages, Medal, Newspaper, ShoppingBag, History, Award,
} from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch, apiUpload, fetchMe } from '@/lib/api-client';
import { useApiQuery, invalidateApi } from '@/lib/api-cache';
import { useAuthStore, type Profile, type Cosmetics } from '@/lib/auth-store';
import { getRankInfo } from '@/lib/rank';
import { cn, formatCompact } from '@/lib/utils';
import { useTheme } from '@/hooks/useTheme';
import { soundFX } from '@/lib/soundFX';
import { tgHaptic } from '@/lib/telegram';
import CosmeticAvatar from '@/components/student/CosmeticAvatar';
import DeleteAccount from '@/components/student/DeleteAccount';
import VerifiedBadge from '@/components/ui/verified-badge';
import ScriptToggle from '@/components/ScriptToggle';
import { StatBento } from '@/components/dashboard/pastel/PastelSections';
import KnowledgeTree from '@/components/student/KnowledgeTree';
import { AudioToggle } from '@/components/SettingsToggles';
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '@/components/ui/dialog';

type ProfileData = {
  profile: {
    username: string; first_name: string; last_name: string; xp: number; level: number;
    coins: number; streak: number; avatar_url: string | null; base_avatar_url?: string | null;
    is_premium: boolean; next_level_xp: number; cosmetics?: Cosmetics;
    role?: 'superadmin' | 'teacher' | 'student'; is_superadmin?: boolean; is_teacher?: boolean; elo_rating?: number;
  };
  solved_today?: number;
  followers_count?: number;
  following_count?: number;
  referral_code: string;
  referral_stats: { referral_count: number; coins_earned: number };
  recent_attempts: { id: number; test_title: string; score: number | null; started_at: string }[];
  recent_battles: { id: number; opponent: string; won: boolean; created_at: string }[];
  badges: { name: string; description: string; rarity: string }[];
  total_badges: number;
};
type InventoryItem = {
  id: number; slug: string; name: string; category_display: string; quantity: number;
  equipped: boolean; is_equippable: boolean;
};
type Post = {
  id: number; title: string; subject_name: string; score: number; reactions_count: number; comments_count: number;
};

const TABS = [
  { id: 'posts', label: 'Postlar', icon: Newspaper },
  { id: 'inventory', label: 'Buyumlar', icon: ShoppingBag },
  { id: 'activity', label: 'Faollik', icon: History },
  { id: 'badges', label: 'Nishonlar', icon: Award },
] as const;
type TabId = (typeof TABS)[number]['id'];

const ACTIVITY_PREVIEW = 3;

/** /profile sahifasi mazmuni: keng ekranda ikki ustun, mobil'da bitta oqim. */
function SettingLabel({ icon: Icon, title, note }: { icon: typeof Sun; title: string; note: string }) {
  return (
    <span className="flex min-w-0 items-center gap-3">
      <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-soft"><Icon className="size-4" /></span>
      <span className="min-w-0">
        <span className="block text-[13px] font-bold">{title}</span>
        <span className="block truncate text-[11px] text-muted-foreground">{note}</span>
      </span>
    </span>
  );
}

export default function ProfileRail() {
  const router = useRouter();
  const { access } = useAuthStore();
  const { isDark, toggleTheme } = useTheme();
  const enabled = !!access;

  const { data, refresh } = useApiQuery<ProfileData>(enabled ? '/api/auth/profile/' : null);
  const { data: inv, refresh: refreshInv } = useApiQuery<{ items: InventoryItem[] }>(enabled ? '/api/shop/inventory/' : null);
  const { data: postsData, refresh: refreshPosts } = useApiQuery<{ posts: Post[] }>(enabled ? '/api/learning/feed/?mine=1' : null);

  const { data: home } = useApiQuery<{ freeze_count?: number; my_rank?: number; missions?: any[]; upcoming_mocks?: any[] }>(enabled ? '/api/dashboard/home/' : null);
  const { data: stats } = useApiQuery<{ accuracy: number; total_tests: number; avg_score: number }>(enabled ? '/api/analytics/' : null);
  const needsRank = Boolean(enabled && home && home.my_rank === undefined);
  const { data: lb } = useApiQuery<{ my_rank: number }>(needsRank ? '/api/leaderboard/' : null);

  const [tab, setTab] = useState<TabId>('activity');
  // Activity lists show 3 items each until expanded; the full lists made the rail very long.
  const [allActivity, setAllActivity] = useState(false);
  const [origin, setOrigin] = useState('');
  const [copied, setCopied] = useState(false);
  const [confirmLogout, setConfirmLogout] = useState(false);
  const [showDelete, setShowDelete] = useState(false);
  const [busy, setBusy] = useState<string | number | null>(null);

  const [editOpen, setEditOpen] = useState(false);
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [avatarFile, setAvatarFile] = useState<File | null>(null);
  const [avatarPreview, setAvatarPreview] = useState<string | null>(null);
  const [removeAvatar, setRemoveAvatar] = useState(false);
  const [saving, setSaving] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => setOrigin(window.location.origin), []);
  useEffect(() => {
    if (data?.profile) useAuthStore.getState().setUser(data.profile as any);
  }, [data]);

  if (!data) return <div className="flex justify-center py-16"><Loader2 className="size-6 animate-spin text-primary" /></div>;

  const p = data.profile;
  const rank = getRankInfo(p.elo_rating || 0);
  const pct = p.next_level_xp > 0 ? Math.min(100, Math.max(0, Math.round((p.xp / p.next_level_xp) * 100))) : 0;
  const fullName = `${p.first_name || p.username} ${p.last_name || ''}`.trim();
  const referralUrl = origin && data.referral_code ? `${origin}/register?ref=${data.referral_code}` : '';
  const items = inv?.items || [];
  const posts = postsData?.posts || [];

  function openEdit() {
    setFirstName(p.first_name || '');
    setLastName(p.last_name || '');
    setAvatarFile(null);
    setAvatarPreview(null);
    setRemoveAvatar(false);
    setEditOpen(true);
  }

  function onFile(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (!f) return;
    if (!f.type.startsWith('image/')) return void toast.error('Faqat rasm fayllari (JPG, PNG, WebP) qabul qilinadi.');
    if (f.size > 10 * 1024 * 1024) return void toast.error('Rasm hajmi 10 MB dan oshmasligi kerak.');
    setAvatarFile(f);
    setRemoveAvatar(false);
    const r = new FileReader();
    r.onload = () => setAvatarPreview(r.result as string);
    r.readAsDataURL(f);
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const fd = new FormData();
      fd.append('first_name', firstName.trim());
      fd.append('last_name', lastName.trim());
      if (avatarFile) fd.append('avatar', avatarFile);
      else if (removeAvatar) fd.append('remove_avatar', 'true');
      const res = await apiUpload<{ ok: boolean; profile: Profile }>('/api/auth/profile/', fd);
      if (res?.profile) useAuthStore.setState({ user: res.profile });
      await refresh();
      soundFX.success();
      toast.success('Profil muvaffaqiyatli yangilandi!');
      setEditOpen(false);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : 'Profilni saqlashda xatolik yuz berdi');
    } finally {
      setSaving(false);
    }
  }

  async function toggleEquip(it: InventoryItem) {
    setBusy(it.slug);
    tgHaptic('medium');
    try {
      const res = await apiFetch<{ ok: boolean; profile?: Profile; error?: string }>(
        `/api/shop/${it.equipped ? 'unequip' : 'equip'}/${it.slug}/`, { method: 'POST' },
      );
      if (res?.ok === false) return void toast.error(res.error || 'Xatolik yuz berdi');
      useAuthStore.getState().setUser(res?.profile ?? (await fetchMe()));
      soundFX.success();
      toast.success(it.equipped ? `${it.name} yechildi` : `${it.name} taqildi!`);
      invalidateApi();
      await refresh();
      await refreshInv();
    } catch (e: any) {
      toast.error(e?.message || 'Xatolik yuz berdi');
    } finally {
      setBusy(null);
    }
  }

  async function deletePost(id: number) {
    if (!confirm("Haqiqatan ham bu postni o'chirmoqchimisiz?")) return;
    setBusy(id);
    try {
      await apiFetch(`/api/learning/feed/${id}/delete/`, { method: 'POST' });
      toast.success("Post o'chirildi");
      refreshPosts();
    } catch (e: any) {
      toast.error(e?.message || "Postni o'chirishda xatolik");
    } finally {
      setBusy(null);
    }
  }

  const empty = (text: string) => <p className="rounded-xl bg-muted/60 px-3 py-4 text-center text-xs text-muted-foreground">{text}</p>;
  const card = 'rounded-[28px] bg-[var(--surface-card)]';

  return (
    <div className="mx-auto grid w-full max-w-xl items-start gap-4 xl:max-w-[1180px] xl:grid-cols-2 xl:gap-6">
      <div className="flex min-w-0 flex-col gap-3">
      {/* Hero */}
      <section data-tour="profile-rail" className="rounded-[32px] bg-lilac p-5 text-center">
        <button type="button" onClick={openEdit} title="Profilni tahrirlash" className="group relative mx-auto block size-24 cursor-pointer rounded-full">
          <CosmeticAvatar
            className="size-full border border-border shadow-2xs"
            src={p.avatar_url}
            name={p.first_name || p.username}
            cosmetics={p.cosmetics}
            fallbackClassName="text-2xl font-bold text-primary"
          />
          <span className="absolute inset-0 flex items-center justify-center rounded-full bg-black/40 text-white opacity-0 transition-opacity group-hover:opacity-100">
            <Camera className="size-5" />
          </span>
          {p.is_premium && (
            <span className="absolute -right-1 -top-1 flex size-7 items-center justify-center rounded-full bg-[#B23A1E] text-white ring-2 ring-card">
              <Crown className="size-3.5 fill-current" />
            </span>
          )}
        </button>
        <div className="mt-3 flex items-center justify-center gap-1">
          <h2 data-no-translit className="truncate text-base font-bold text-foreground">{fullName}</h2>
          <VerifiedBadge role={p.role} isSuperadmin={p.is_superadmin} isTeacher={p.is_teacher} size="xs" />
        </div>
        <p className="font-mono text-[11px] text-muted-foreground">@{p.username}</p>
        <div className="mt-2 flex flex-wrap items-center justify-center gap-2 text-xs text-muted-foreground">
          <span className="rounded-full bg-[var(--surface-card)] px-3 py-1.5"><b className="text-foreground tabular-nums">{data.followers_count ?? 0}</b> kuzatuvchi</span>
          <span className="rounded-full bg-[var(--surface-card)] px-3 py-1.5"><b className="text-foreground tabular-nums">{data.following_count ?? 0}</b> kuzatilmoqda</span>
        </div>
        <div className="mt-2 flex flex-wrap items-center justify-center gap-1.5 text-[11px] font-semibold">
          <span className="rounded-full bg-[var(--surface-card)] px-2 py-0.5">{p.level}-daraja</span>
          <span className="rounded-full bg-[var(--surface-card)] px-2 py-0.5">{rank.title}</span>
        </div>
        <div className="mt-4">
          <div className="flex items-baseline justify-between text-[11px] font-semibold text-muted-foreground">
            <span className="tabular-nums">{p.xp.toLocaleString('uz-UZ')} XP · {p.level + 1}-darajagacha</span>
            <span className="font-bold tabular-nums text-primary">{pct}%</span>
          </div>
          <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-[var(--surface-card)]">
            <div className="h-full rounded-full bg-primary transition-all duration-500" style={{ width: `${Math.max(3, pct)}%` }} />
          </div>
        </div>
        <div className="mt-4 flex gap-2">
          <button type="button" onClick={openEdit} className="flex h-9 flex-1 cursor-pointer items-center justify-center gap-1.5 rounded-full bg-primary text-xs font-bold text-primary-foreground">
            <Pencil className="size-3.5" /> Tahrirlash
          </button>
          <Link href="/premium" className="flex h-9 flex-1 items-center justify-center gap-1.5 rounded-full bg-[var(--surface-card)] text-xs font-bold text-foreground">
            {p.is_premium ? <Crown className="size-3.5 text-[#B23A1E]" /> : <Lock className="size-3.5" />}
            {p.is_premium ? 'PRO faol' : "PRO-ga o'tish"}
          </Link>
        </div>
      </section>

      {/* Ko'rsatkichlar, kunlik vazifalar, yaqin mock testlar */}
      <div className="theme-pastel space-y-3 !bg-transparent">
      <StatBento
        compact
        streak={p.streak || 0}
        freezeCount={home?.freeze_count ?? 0}
        xp={p.xp}
        coins={p.coins || 0}
        accuracy={stats?.accuracy}
        totalTests={stats?.total_tests}
        avgScore={stats?.avg_score}
        rank={home?.my_rank ?? lb?.my_rank}
      />
      <Link href="/progress" className="ps-card flex items-center justify-between !rounded-card px-4 py-3 text-[13px] font-bold transition-colors hover:bg-[var(--ps-neutral)]">
        Batafsil statistika
        <ChevronRight className="size-4 text-muted-foreground" />
      </Link>
      {/* Bilim ildizi — profil sahifasidagi jonli daraxt */}
      <section className="ps-card overflow-hidden !rounded-hero p-4">
        <p className="ps-eyebrow px-1 text-[var(--text-muted)]">Bilim ildizi</p>
        <div className="mt-2 flex justify-center overflow-hidden rounded-card bg-gradient-to-b from-[#DDEEF7] to-[#E2F0E6] p-3 dark:from-[#1F2733] dark:to-[#1C2A23]">
          <KnowledgeTree level={p.level} xpProgress={pct} streak={p.streak} badges={data.badges.length} />
        </div>
      </section>
      </div>

      {/* Taklif dasturi */}
      <section className={cn(card, 'p-4')}>
        <p className="flex items-center gap-1.5 text-xs font-bold text-foreground"><Gift className="size-3.5 text-primary" /> Do&apos;stni taklif qiling — tanga oling</p>
        <p className="mt-1 text-[11px] text-muted-foreground">
          {data.referral_stats.referral_count} ta do&apos;st · {data.referral_stats.coins_earned} tanga ishlangan
        </p>
        <div className="mt-2.5 flex items-center gap-1.5 rounded-lg bg-muted/70 p-1 pl-3">
          <input readOnly value={referralUrl} aria-label="Taklif havolasi" className="min-w-0 flex-1 bg-transparent font-mono text-[11px] text-foreground outline-none" />
          <button
            type="button"
            aria-label="Havolani nusxalash"
            onClick={() => {
              if (!referralUrl) return;
              navigator.clipboard.writeText(referralUrl);
              setCopied(true);
              tgHaptic('light');
              toast.success('Taklif havolasi nusxalandi!');
              setTimeout(() => setCopied(false), 2000);
            }}
            className="flex size-7 shrink-0 cursor-pointer items-center justify-center rounded-md bg-primary text-white"
          >
            {copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
          </button>
        </div>
      </section>

      </div>

      <div className="flex min-w-0 flex-col gap-3">
      {/* Bo'limlar */}
      <section className={cn(card, 'p-3')}>
        <div className="grid grid-cols-4 gap-1 rounded-xl bg-muted/60 p-1">
          {TABS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              aria-pressed={tab === id}
              className={cn(
                'flex cursor-pointer flex-col items-center gap-0.5 rounded-lg py-1.5 text-[10px] font-semibold transition-colors',
                tab === id ? 'bg-card text-foreground shadow-2xs' : 'text-muted-foreground hover:text-foreground',
              )}
            >
              <Icon className="size-3.5" />
              {label}
            </button>
          ))}
        </div>

        <div className="mt-3 space-y-1.5">
          {tab === 'posts' && (posts.length === 0 ? empty("Hali post yo'q.") : posts.map((po) => (
            <div key={po.id} className="flex items-center gap-2 rounded-xl bg-muted/60 p-2.5">
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-bold text-foreground">{po.title}</p>
                <p className="text-[11px] text-muted-foreground">{po.subject_name} · {po.score}% · ♥ {po.reactions_count}</p>
              </div>
              <button type="button" disabled={busy === po.id} onClick={() => deletePost(po.id)} aria-label="Postni o'chirish" className="flex size-7 cursor-pointer items-center justify-center rounded-md text-muted-foreground hover:bg-destructive/10 hover:text-destructive">
                {busy === po.id ? <Loader2 className="size-3.5 animate-spin" /> : <Trash2 className="size-3.5" />}
              </button>
            </div>
          )))}

          {tab === 'inventory' && (items.length === 0 ? empty("Buyum yo'q.") : items.map((it) => (
            <div key={it.id} className="flex items-center gap-2 rounded-xl bg-muted/60 p-2.5">
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-bold text-foreground">{it.name}{it.quantity > 1 ? ` ×${it.quantity}` : ''}</p>
                <p className="text-[11px] text-muted-foreground">{it.category_display}</p>
              </div>
              {it.is_equippable && (
                <button
                  type="button"
                  disabled={busy === it.slug}
                  onClick={() => toggleEquip(it)}
                  className={cn('h-7 cursor-pointer rounded-md px-2.5 text-[11px] font-bold', it.equipped ? 'bg-primary text-white' : 'border border-border text-foreground hover:bg-muted')}
                >
                  {busy === it.slug ? <Loader2 className="size-3 animate-spin" /> : it.equipped ? 'Yechish' : 'Taqish'}
                </button>
              )}
            </div>
          )))}
          {tab === 'inventory' && (
            <Link href="/shop" className="flex items-center justify-between rounded-xl px-2.5 py-2 text-xs font-semibold text-primary hover:bg-muted/70">
              Do&apos;kon <ChevronRight className="size-3.5" />
            </Link>
          )}

          {tab === 'activity' && (
            <>
              <p className="px-1 text-[11px] font-bold uppercase tracking-wide text-muted-foreground">So&apos;nggi testlar</p>
              {data.recent_attempts.length === 0 ? empty('Hali test yechilmagan.') : (allActivity ? data.recent_attempts : data.recent_attempts.slice(0, ACTIVITY_PREVIEW)).map((a) => (
                <Link key={a.id} href={`/tests/${a.id}/feedback`} className="flex items-center gap-2 rounded-xl bg-muted/60 p-2.5 hover:bg-muted">
                  <span className={cn('flex size-9 shrink-0 items-center justify-center rounded-full text-[11px] font-black', a.score === null ? 'bg-muted text-muted-foreground' : a.score >= 80 ? 'bg-primary text-white' : a.score >= 50 ? 'bg-[#E0A81B] text-white' : 'bg-destructive text-white')}>
                    {a.score !== null ? `${a.score.toFixed(0)}%` : '—'}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-xs font-bold text-foreground">{a.test_title}</span>
                    <span className="text-[11px] text-muted-foreground">{new Date(a.started_at).toLocaleDateString('uz-UZ')}</span>
                  </span>
                </Link>
              ))}
              <p className="px-1 pt-1 text-[11px] font-bold uppercase tracking-wide text-muted-foreground">
                Arena · {data.recent_battles.filter((b) => b.won).length}/{data.recent_battles.length} g&apos;alaba
              </p>
              {data.recent_battles.length === 0 ? empty("Hali arena jangi yo'q.") : (allActivity ? data.recent_battles : data.recent_battles.slice(0, ACTIVITY_PREVIEW)).map((b) => (
                <div key={b.id} className="flex items-center gap-2 rounded-xl bg-muted/60 p-2.5">
                  <span className={cn('flex size-9 shrink-0 items-center justify-center rounded-full text-[11px] font-black text-white', b.won ? 'bg-primary' : 'bg-destructive')}>{b.won ? 'G' : 'M'}</span>
                  <span className="min-w-0 flex-1">
                    <span data-no-translit className="block truncate text-xs font-bold text-foreground">{b.opponent}</span>
                    <span className="text-[11px] text-muted-foreground">{new Date(b.created_at).toLocaleDateString('uz-UZ')}</span>
                  </span>
                </div>
              ))}
              {(data.recent_attempts.length > ACTIVITY_PREVIEW || data.recent_battles.length > ACTIVITY_PREVIEW) && (
                <button
                  type="button"
                  onClick={() => setAllActivity((v) => !v)}
                  aria-expanded={allActivity}
                  className="flex w-full items-center justify-center gap-1 rounded-xl px-2.5 py-2 text-xs font-semibold text-primary hover:bg-muted/70"
                >
                  {allActivity ? "Kamroq ko'rsatish" : 'Hammasini ko\'rish'}
                  <ChevronRight className={cn('size-3.5 transition-transform', allActivity ? '-rotate-90' : 'rotate-90')} />
                </button>
              )}
            </>
          )}

          {tab === 'badges' && (
            <>
              <p className="px-1 text-[11px] font-semibold text-muted-foreground">{data.badges.length} / {data.total_badges} nishon</p>
              {data.badges.length === 0 ? empty("Hali nishon yo'q.") : data.badges.map((b) => (
                <div key={b.name} className="flex items-center gap-2 rounded-xl bg-muted/60 p-2.5">
                  <Medal className="size-5 shrink-0 text-[#B23A1E]" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-xs font-bold text-foreground">{b.name}</span>
                    <span className="block truncate text-[11px] text-muted-foreground">{b.description}</span>
                  </span>
                </div>
              ))}
            </>
          )}
        </div>
      </section>

      {/* Sozlamalar */}
      <section className={cn(card, 'divide-y divide-border px-4')}>
        <h2 className="ps-display py-3 text-base">Sozlamalar</h2>
        <div className="flex items-center justify-between gap-3 py-3">
          <SettingLabel icon={Languages} title="Yozuv" note="Yangi lotin yoki kirill" />
          <ScriptToggle />
        </div>
        <div className="flex items-center justify-between gap-3 py-3">
          <SettingLabel icon={Sun} title="Rejim" note="Yorug' yoki tungi" />
          <span className="flex shrink-0 rounded-full bg-soft p-1">
            {[false, true].map((dark) => (
              <button
                key={String(dark)}
                type="button"
                aria-pressed={isDark === dark}
                onClick={() => { if (isDark !== dark) { tgHaptic('light'); toggleTheme(); } }}
                className={cn('cursor-pointer rounded-full px-3 py-1.5 text-xs font-bold', isDark === dark && 'bg-ink text-white')}
              >
                {dark ? 'Tungi' : "Yorug'"}
              </button>
            ))}
          </span>
        </div>
        <div className="-mx-4">
          <AudioToggle />
        </div>
      </section>

      {/* Hisob amallari — Sozlamalar kartasi bilan bir xil qatorlar */}
      <section className={cn(card, 'divide-y divide-border px-4')}>
        <div className="flex min-h-[4.25rem] items-center justify-between gap-3 py-4">
          <span className="min-w-0">
            <span className="block text-xs font-semibold text-foreground">Akkauntdan chiqish</span>
            <span className="block truncate text-[11px] text-muted-foreground">Bu qurilmada</span>
          </span>
          {confirmLogout ? (
            <span className="flex shrink-0 gap-2">
              <button type="button" onClick={() => setConfirmLogout(false)} className="ios-spring h-10 min-w-[5.5rem] cursor-pointer rounded-full border border-border bg-card px-4 text-xs font-bold shadow-2xs">
                Yo&apos;q
              </button>
              <button
                type="button"
                onClick={() => { useAuthStore.getState().logout(); router.replace('/login'); }}
                className="ios-spring h-10 min-w-[5.5rem] cursor-pointer rounded-full bg-[var(--ps-coral)] px-4 text-xs font-bold text-white"
              >
                Ha, chiqish
              </button>
            </span>
          ) : (
            <button
              type="button"
              onClick={() => setConfirmLogout(true)}
              className="ios-spring flex h-10 min-w-[7.5rem] shrink-0 cursor-pointer items-center justify-center gap-1.5 rounded-full bg-[var(--ps-coral)] px-4 text-xs font-bold text-white shadow-2xs hover:brightness-95"
            >
              <LogOut className="size-4" /> Chiqish
            </button>
          )}
        </div>

        {showDelete ? (
          <div className="py-4"><DeleteAccount /></div>
        ) : (
          <div className="flex min-h-[4.25rem] items-center justify-between gap-3 py-4">
            <span className="min-w-0">
              <span className="block text-xs font-semibold text-foreground">Akkauntni o&apos;chirish</span>
              <span className="block truncate text-[11px] text-muted-foreground">Qaytarib bo&apos;lmaydi</span>
            </span>
            <button
              type="button"
              onClick={() => setShowDelete(true)}
              className="ios-spring flex h-10 min-w-[7.5rem] shrink-0 cursor-pointer items-center justify-center gap-1.5 rounded-full border border-border bg-card px-4 text-xs font-bold text-destructive shadow-2xs hover:bg-destructive/10"
            >
              <Trash2 className="size-4" /> O&apos;chirish
            </button>
          </div>
        )}
      </section>

      </div>

      {/* Tahrirlash modali */}
      <Dialog open={editOpen} onOpenChange={(o) => { if (!saving) setEditOpen(o); }}>
        <DialogContent className="max-w-sm">
          <DialogTitle>Profilni tahrirlash</DialogTitle>
          <DialogDescription>Ism, familiya va rasmni o&apos;zgartiring.</DialogDescription>
          <form onSubmit={save} className="space-y-4">
            <div className="flex flex-col items-center gap-2">
              <button type="button" onClick={() => fileRef.current?.click()} className="relative size-24 cursor-pointer overflow-hidden rounded-full bg-muted">
                {avatarPreview ? (
                  <img src={avatarPreview} alt="Preview" className="size-full object-cover" />
                ) : (
                  <CosmeticAvatar
                    className="size-full"
                    src={removeAvatar ? null : p.base_avatar_url || p.avatar_url}
                    name={firstName || p.username}
                    cosmetics={p.cosmetics}
                    fallbackClassName="text-2xl"
                  />
                )}
              </button>
              <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp,image/gif" className="hidden" onChange={onFile} />
              <div className="flex gap-2 text-xs font-semibold">
                <button type="button" onClick={() => fileRef.current?.click()} className="cursor-pointer rounded-full bg-muted px-3 py-1.5">Rasm yuklash</button>
                {(avatarPreview || (!removeAvatar && (p.base_avatar_url || p.avatar_url))) && (
                  <button
                    type="button"
                    onClick={() => { setAvatarFile(null); setAvatarPreview(null); setRemoveAvatar(true); if (fileRef.current) fileRef.current.value = ''; }}
                    className="cursor-pointer rounded-full bg-destructive/10 px-3 py-1.5 text-destructive"
                  >
                    O&apos;chirish
                  </button>
                )}
              </div>
            </div>
            <input value={firstName} onChange={(e) => setFirstName(e.target.value)} placeholder="Ism" maxLength={50} aria-label="Ism" className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm outline-none focus:border-primary" />
            <input value={lastName} onChange={(e) => setLastName(e.target.value)} placeholder="Familiya" maxLength={50} aria-label="Familiya" className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm outline-none focus:border-primary" />
            <div className="grid grid-cols-2 gap-2">
              <button type="button" disabled={saving} onClick={() => setEditOpen(false)} className="h-10 cursor-pointer rounded-lg border border-border text-sm font-semibold">Bekor qilish</button>
              <button type="submit" disabled={saving} className="flex h-10 cursor-pointer items-center justify-center gap-2 rounded-lg bg-primary text-sm font-bold text-white">
                {saving ? <Loader2 className="size-4 animate-spin" /> : 'Saqlash'}
              </button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
