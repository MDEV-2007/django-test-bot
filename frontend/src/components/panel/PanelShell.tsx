'use client';

import { useState, useEffect, useMemo } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  LayoutDashboard, Users, GraduationCap, BookMarked, ShoppingBag, FileCheck2,
  BookOpen, Gamepad2, ClipboardList, CreditCard, Megaphone, ScrollText, Settings,
  LogOut, ArrowLeft, ShieldCheck, ShieldAlert, HardDrive, Bot, Menu, X, ChevronRight, ChevronDown,
  MessageSquareHeart, TrendingUp, TicketPercent, Send, Server, Sliders, Lock, KeyRound, Copy, Check,
  Clapperboard, Flag, Lightbulb, Tags, BrainCircuit, Trophy, CalendarClock, Timer, Wallet, Handshake,
  Building2, Banknote, ShieldX, Cpu, Star, PanelLeftClose, PanelLeftOpen, FolderKanban,
  School, LineChart, CircleDollarSign, Rocket, Wrench, Inbox, Bell, BarChart3, Newspaper, Search,
} from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import { openSocket } from '@/lib/ws-client';
import { useInbox } from '@/components/panel/inbox-store';
import { ConfirmHost } from '@/components/panel/ConfirmDialog';
import { CommandPalette, type PaletteLink } from '@/components/panel/CommandPalette';
import { useAuthStore } from '@/lib/auth-store';
import { Button } from '@/components/ui/button';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { cn } from '@/lib/utils';

type Icon = typeof LayoutDashboard;
/** Panel module the user needs (accounts/panel_scopes.py): '*' any panel user, 'super' superadmin only. */
type NavItem = { href: string; label: string; icon: Icon; scope?: string };
type NavModule = { label: string; icon: Icon; scope: string; items: NavItem[] };

/* 8 modul (PANEL_REDESIGN_AUDIT_2026-12-01 §2). Har funksiya o'z URLida (`?tab=` yo'q).
   Bitta havolali modul sarlavhasiz oddiy havola bo'lib chiziladi. */
const NAV: NavModule[] = [
  { label: 'Bosh sahifa', icon: LayoutDashboard, scope: 'growth', items: [
    { href: '/panel', label: 'Bosh sahifa', icon: LayoutDashboard },
  ] },
  { label: 'Inbox', icon: Inbox, scope: '*', items: [
    { href: '/panel/inbox', label: 'Inbox', icon: Inbox },
  ] },
  { label: 'Foydalanuvchilar', icon: Users, scope: 'users', items: [
    { href: '/panel/users', label: 'Foydalanuvchilar', icon: Users },
    { href: '/panel/teachers', label: "O'qituvchilar", icon: GraduationCap },
  ] },
  { label: 'Kontent', icon: FolderKanban, scope: 'content', items: [
    { href: '/panel/subjects', label: 'Fanlar', icon: BookMarked },
    { href: '/panel/tests', label: 'Testlar', icon: FileCheck2 },
    { href: '/panel/lessons', label: 'Darslar', icon: BookOpen },
    { href: '/panel/games', label: "O'yinlar", icon: Gamepad2 },
    { href: '/panel/reels', label: 'Bilim Reels', icon: Clapperboard },
    { href: '/panel/question-reports', label: 'Savol shikoyatlari', icon: Flag },
    { href: '/panel/explanation-drafts', label: 'AI izoh qoralamalari', icon: Lightbulb },
    { href: '/panel/topic-tagging', label: 'Mavzu biriktirish', icon: Tags },
  ] },
  { label: 'Imtihonlar', icon: School, scope: 'exams', items: [
    { href: '/panel/mocks', label: 'Mock imtihonlar', icon: Trophy },
    { href: '/panel/exams/events', label: 'Mock tadbirlar', icon: CalendarClock },
    { href: '/panel/attempts', label: 'Barcha natijalar', icon: ClipboardList },
    { href: '/panel/stress-exam', label: 'Stress simulyator', icon: Timer },
    { href: '/panel/exams/anticheat', label: 'Anti-cheat', icon: ShieldAlert },
  ] },
  { label: "Ta'lim analitikasi", icon: BrainCircuit, scope: 'learning', items: [
    { href: '/panel/intelligence', label: 'Learning Intelligence', icon: BrainCircuit },
    { href: '/panel/insights', label: 'Platforma tahlili', icon: BarChart3 },
  ] },
  { label: 'Moliya', icon: CircleDollarSign, scope: 'finance', items: [
    { href: '/panel/finance', label: 'Tushum', icon: TrendingUp },
    { href: '/panel/payments', label: "To'lovlar", icon: CreditCard },
    { href: '/panel/plans', label: 'Tariflar', icon: Wallet },
    { href: '/panel/promocodes', label: 'Promokodlar', icon: TicketPercent },
    { href: '/panel/partners', label: 'Hamkorlar', icon: Handshake },
    { href: '/panel/shop', label: "Do'kon", icon: ShoppingBag },
  ] },
  { label: 'Reklama', icon: Megaphone, scope: 'ads', items: [
    { href: '/panel/advertisers', label: 'Reklama beruvchilar', icon: Building2 },
    { href: '/panel/campaigns', label: 'Kampaniyalar', icon: Megaphone },
    { href: '/panel/ads/deposits', label: 'Depozitlar', icon: Banknote },
    { href: '/panel/ads/fraud', label: "Fraud va e'tirozlar", icon: ShieldX },
  ] },
  { label: "O'sish va aloqa", icon: Rocket, scope: 'growth', items: [
    { href: '/panel/growth', label: "O'sish analitikasi", icon: LineChart },
    { href: '/panel/broadcast', label: 'Xabarlar (broadcast)', icon: Send, scope: 'super' },
    { href: '/panel/telegram-posts', label: 'Telegram postlar', icon: Newspaper },
    { href: '/panel/telegram', label: 'Telegram bot', icon: Bot, scope: 'super' },
    { href: '/panel/community', label: 'Hamjamiyat', icon: MessageSquareHeart },
    { href: '/panel/surveys', label: 'Sharhlar va fikrlar', icon: Star },
  ] },
  { label: 'Tizim', icon: Wrench, scope: 'super', items: [
    { href: '/panel/system/health', label: 'Server va loglar', icon: Server },
    { href: '/panel/system/backup', label: 'Zaxira (backup)', icon: HardDrive },
    { href: '/panel/system/ai', label: 'AI tokenlar', icon: Cpu },
    { href: '/panel/features', label: 'Funksiya flaglari', icon: Sliders },
    { href: '/panel/settings', label: 'Sozlamalar', icon: Settings },
    { href: '/panel/audit-log', label: 'Audit jurnali', icon: ScrollText },
  ] },
];

/** The sidebar a user sees: superadmin ('*') everything, staff only their modules. */
function visibleNav(scopes: '*' | string[]): NavModule[] {
  const ok = (scope: string) => scopes === '*' || scope === '*' || (scope !== 'super' && scopes.includes(scope));
  return NAV.filter((m) => ok(m.scope))
    .map((m) => ({ ...m, items: m.items.filter((i) => ok(i.scope ?? m.scope)) }))
    .filter((m) => m.items.length > 0);
}

const paletteLinks = (nav: NavModule[]): PaletteLink[] =>
  nav.flatMap((m) => m.items.map((i) => ({ href: i.href, label: i.label, group: m.label, icon: i.icon })));

const RAIL_KEY = 'panel:rail';
const OPEN_KEY = 'panel:open-modules';

function isActive(pathname: string, href: string) {
  if (href === '/panel') return pathname === '/panel';
  return pathname === href || pathname.startsWith(href + '/');
}

function findCurrent(pathname: string) {
  for (const mod of NAV) {
    const item = mod.items.find((i) => isActive(pathname, i.href));
    if (item) return { mod, item };
  }
  return null;
}

function Badge({ n }: { n: number }) {
  return (
    <span className="ml-auto min-w-5 shrink-0 rounded-full bg-[var(--accent)] px-1.5 text-center text-[11px] font-semibold tabular-nums leading-5 text-white">
      {n > 99 ? '99+' : n}
    </span>
  );
}

function NavLink({ item, active, rail, badge = 0, onNavigate }: { item: NavItem; active: boolean; rail: boolean; badge?: number; onNavigate?: () => void }) {
  const Icon = item.icon;
  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      title={rail ? item.label : undefined}
      aria-label={rail ? item.label : undefined}
      aria-current={active ? 'page' : undefined}
      className={cn(
        'relative flex items-center gap-2.5 rounded-lg text-sm transition-colors',
        rail ? 'justify-center py-2' : 'px-2.5 py-1.5',
        active
          ? 'bg-[var(--accent-soft)] font-semibold text-[var(--accent-text)] before:absolute before:inset-y-1.5 before:-left-2.5 before:w-1 before:rounded-r-full before:bg-[var(--accent)]'
          : 'text-muted-foreground hover:bg-muted/60 hover:text-foreground',
      )}
    >
      <Icon className={cn('size-4 shrink-0', active && 'text-[var(--accent-text)]')} strokeWidth={1.75} />
      {!rail && <span className="truncate">{item.label}</span>}
      {badge > 0 && (rail
        ? <span className="absolute right-1.5 top-1.5 size-1.5 rounded-full bg-[var(--accent)]" aria-label={`${badge} ta kutilmoqda`} />
        : <Badge n={badge} />)}
    </Link>
  );
}

/** Sidebar href -> waiting count. Queue hrefs may carry a query (?status=pending); the sidebar's don't. */
function useBadges() {
  const data = useInbox((st) => st.data);
  const out: Record<string, number> = {};
  if (!data) return out;
  for (const q of data.items) {
    const href = q.href.split('?')[0];
    out[href] = (out[href] ?? 0) + q.count;
  }
  out['/panel/inbox'] = data.total;
  return out;
}

function moduleBadge(mod: NavModule, badges: Record<string, number>) {
  return mod.items.reduce((n, i) => n + (badges[i.href] ?? 0), 0);
}

function InboxBell() {
  const total = useInbox((st) => st.data?.total ?? 0);
  return (
    <Link href="/panel/inbox" className="relative flex size-10 items-center justify-center rounded-full border border-border bg-card text-muted-foreground shadow-sm transition-colors hover:text-foreground"
      aria-label={total ? `Inbox: ${total} ta kutilmoqda` : 'Inbox'} title="Inbox">
      <Bell className="size-4" strokeWidth={1.75} />
      {total > 0 && (
        <span className="absolute -right-0.5 -top-0.5 min-w-4 rounded-full bg-[var(--accent)] px-1 text-center text-[10px] font-bold leading-4 text-white tabular-nums">
          {total > 99 ? '99+' : total}
        </span>
      )}
    </Link>
  );
}

/** While MFA is passed: refresh the inbox every minute, and at once when the server pushes a
 *  notification (new pending payment, new registration) over the existing admin WebSocket. */
function useInboxLive(enabled: boolean) {
  const load = useInbox((st) => st.load);
  useEffect(() => {
    if (!enabled) return;
    load();
    const timer = setInterval(load, 60_000);
    let ws: WebSocket | null = null;
    let closed = false;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const connect = () => {
      ws = openSocket('/ws/panel/notifications/');
      ws.onmessage = (e) => {
        try {
          const msg = JSON.parse(e.data) as { title?: string; message?: string; url?: string };
          toast.info(msg.title || 'Yangi hodisa', {
            description: msg.message,
            action: msg.url ? { label: 'Ochish', onClick: () => { window.location.href = msg.url!; } } : undefined,
          });
        } catch { /* noto'g'ri xabar — e'tiborsiz */ }
        load();
      };
      // Uzilsa 30 s dan keyin qayta ulanadi; 60 s lik yangilash baribir ishlaydi.
      ws.onclose = () => { if (!closed) retry = setTimeout(connect, 30_000); };
    };
    connect();
    return () => {
      closed = true;
      clearInterval(timer);
      clearTimeout(retry);
      ws?.close();
    };
  }, [enabled, load]);
}

function SidebarContent({ nav, rail = false, onNavigate, onLockMfa }: { nav: NavModule[]; rail?: boolean; onNavigate?: () => void; onLockMfa?: () => void }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuthStore();
  const activeModule = findCurrent(pathname)?.mod.label;
  const badges = useBadges();
  const [open, setOpen] = useState<string[]>([]);

  useEffect(() => {
    try { setOpen(JSON.parse(localStorage.getItem(OPEN_KEY) || '[]')); } catch { /* buzuq qiymat — bo'sh ro'yxat */ }
  }, []);

  const toggle = (label: string) => {
    setOpen((prev) => {
      const next = prev.includes(label) ? prev.filter((l) => l !== label) : [...prev, label];
      localStorage.setItem(OPEN_KEY, JSON.stringify(next));
      return next;
    });
  };

  return (
    <div className="flex h-full flex-col">
      <div className={cn('flex h-14 shrink-0 items-center gap-2.5 border-b border-border', rail ? 'justify-center' : 'px-4')}>
        <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-violet-400 to-indigo-600 text-white shadow-sm shadow-indigo-500/30">
          <ShieldCheck className="size-4" strokeWidth={2} />
        </div>
        {!rail && (
          <div className="min-w-0 flex-1">
            <p className="truncate text-base font-bold tracking-tight text-foreground">IlmIldizi</p>
            <p className="truncate text-[11px] text-muted-foreground">Boshqaruv paneli · 2FA</p>
          </div>
        )}
      </div>

      <nav className={cn('flex-1 overflow-y-auto py-3', rail ? 'space-y-1 px-2' : 'space-y-0.5 px-2.5')} aria-label="Panel bo'limlari">
        {nav.map((mod) => {
          if (mod.items.length === 1 || rail) {
            return (
              <div key={mod.label} className={cn(rail && 'space-y-1 border-t border-border pt-1 first:border-0 first:pt-0')}>
                {mod.items.map((item) => (
                  <NavLink key={item.href} item={item} rail={rail} onNavigate={onNavigate} badge={badges[item.href]}
                    active={isActive(pathname, item.href)} />
                ))}
              </div>
            );
          }
          const ModIcon = mod.icon;
          const isOpen = mod.label === activeModule || open.includes(mod.label);
          return (
            <div key={mod.label}>
              <button
                type="button"
                onClick={() => toggle(mod.label)}
                aria-expanded={isOpen}
                className={cn(
                  'flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-sm transition-colors hover:bg-muted/60',
                  mod.label === activeModule ? 'text-foreground' : 'text-muted-foreground hover:text-foreground',
                )}
              >
                <ModIcon className="size-4 shrink-0" strokeWidth={1.75} />
                <span className="flex-1 truncate text-left font-medium">{mod.label}</span>
                {!isOpen && moduleBadge(mod, badges) > 0 && <Badge n={moduleBadge(mod, badges)} />}
                <ChevronDown className={cn('size-3.5 shrink-0 transition-transform', !isOpen && '-rotate-90')} />
              </button>
              {isOpen && (
                <div className="mb-1 ml-[17px] space-y-0.5 border-l border-border pl-2">
                  {mod.items.map((item) => (
                    <NavLink key={item.href} item={item} rail={false} onNavigate={onNavigate} badge={badges[item.href]}
                      active={isActive(pathname, item.href)} />
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </nav>

      <div className={cn('shrink-0 space-y-1 border-t border-border py-2', rail ? 'px-2' : 'px-2.5')}>
        <Link
          href="/dashboard"
          onClick={onNavigate}
          title={rail ? 'Saytga qaytish' : undefined}
          className={cn('flex items-center gap-2.5 rounded-md py-1.5 text-sm text-muted-foreground transition-colors hover:bg-muted/60 hover:text-foreground',
            rail ? 'justify-center' : 'px-2.5')}
        >
          <ArrowLeft className="size-4" strokeWidth={1.75} />
          {!rail && <span>Saytga qaytish</span>}
        </Link>

        <div className={cn('flex items-center gap-2', rail ? 'flex-col py-1' : 'px-1.5 py-1')}>
          <Avatar className="size-7">
            <AvatarImage src={user?.avatar_url ?? undefined} alt="" />
            <AvatarFallback className="text-[10px]">
              {(user?.first_name || user?.username || '?').slice(0, 2).toUpperCase()}
            </AvatarFallback>
          </Avatar>
          {!rail && (
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-medium text-foreground">{user?.first_name || user?.username}</p>
              <p className="truncate text-[11px] text-muted-foreground">@{user?.username}</p>
            </div>
          )}
          {onLockMfa && (
            <Button variant="ghost" size="icon" className="size-7 text-muted-foreground hover:text-foreground"
              title="MFA ni qayta qulflash (2FA)" aria-label="MFA ni qayta qulflash" onClick={onLockMfa}>
              <Lock className="size-3.5" />
            </Button>
          )}
          <Button variant="ghost" size="icon" className="size-7 text-muted-foreground hover:text-[var(--danger-text)]"
            title="Tizimdan chiqish" aria-label="Tizimdan chiqish" onClick={() => { logout(); router.push('/login'); }}>
            <LogOut className="size-3.5" />
          </Button>
        </div>
      </div>
    </div>
  );
}

type MfaState = {
  loading: boolean;
  enrolled: boolean;
  verified: boolean;
  scopes?: '*' | string[];
  secret?: string;
  otpauth_uri?: string;
  qr_svg?: string;
  recovery_codes?: string[];
};

export default function PanelShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [rail, setRail] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [mfa, setMfa] = useState<MfaState>({ loading: true, enrolled: false, verified: false });
  const [code, setCode] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [copiedSecret, setCopiedSecret] = useState(false);
  const [copiedRecovery, setCopiedRecovery] = useState(false);
  const current = findCurrent(pathname);
  const nav = useMemo(() => visibleNav(mfa.scopes ?? []), [mfa.scopes]);

  const fetchMfaStatus = async (reset = false) => {
    try {
      setMfa((prev) => ({ ...prev, loading: true }));
      setErrorMsg('');
      setCode('');
      const data = await apiFetch<{
        enrolled: boolean;
        verified: boolean;
        scopes?: '*' | string[];
        secret?: string;
        otpauth_uri?: string;
        qr_svg?: string;
      }>(reset ? '/api/panel/mfa/status/?reset=1' : '/api/panel/mfa/status/');
      setMfa({
        loading: false,
        enrolled: data.enrolled,
        verified: data.verified,
        scopes: data.scopes,
        secret: data.secret,
        otpauth_uri: data.otpauth_uri,
        qr_svg: data.qr_svg,
      });
      // Server MFA talab qilib sahifani qayta yuklagan bo'lsa (api-client) — bayroqni tozalaymiz.
      if (data.verified) sessionStorage.removeItem('ilm_mfa_reload');
      if (reset) {
        toast.info('Yangi QR kod va maxfiy kalit yaratildi');
      }
    } catch {
      setMfa({ loading: false, enrolled: false, verified: false });
    }
  };

  useEffect(() => {
    const prevTheme = document.documentElement.dataset.theme;
    document.documentElement.dataset.theme = 'light';
    fetchMfaStatus();
    setRail(localStorage.getItem(RAIL_KEY) === '1');
    return () => {
      document.documentElement.dataset.theme = prevTheme || 'light';
    };
  }, []);

  const handleEnrollSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!code.trim() || submitting) return;
    setSubmitting(true);
    setErrorMsg('');
    try {
      const res = await apiFetch<{ ok: boolean; recovery_codes?: string[]; error?: string }>(
        '/api/panel/mfa/enroll/',
        { method: 'POST', body: JSON.stringify({ code: code.trim() }) }
      );
      if (res.ok) {
        toast.success('2-bosqichli MFA himoyasi faollashtirildi!');
        setCode('');
        setMfa((prev) => ({
          ...prev,
          enrolled: true,
          verified: false,
          recovery_codes: res.recovery_codes || [],
        }));
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Tasdiqlash kodi noto'g'ri.";
      setErrorMsg(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerifySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!code.trim() || submitting) return;
    setSubmitting(true);
    setErrorMsg('');
    try {
      const res = await apiFetch<{ ok: boolean; used_recovery_code?: boolean }>(
        '/api/panel/mfa/verify/',
        { method: 'POST', body: JSON.stringify({ code: code.trim() }) }
      );
      if (res.ok) {
        toast.success(
          res.used_recovery_code
            ? 'Zaxira kodi orqali tasdiqlandi!'
            : 'MFA muvaffaqiyatli tasdiqlandi!'
        );
        setCode('');
        setMfa((prev) => ({ ...prev, verified: true, recovery_codes: undefined }));
        sessionStorage.removeItem('ilm_mfa_reload');
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Kod noto'g'ri yoki muddati o'tgan.";
      setErrorMsg(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const panelOpen = !mfa.loading && mfa.enrolled && mfa.verified && !mfa.recovery_codes;
  useInboxLive(panelOpen);

  // Ctrl+K / Cmd+K opens the command palette anywhere in the panel.
  useEffect(() => {
    if (!panelOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [panelOpen]);

  const toggleRail = () => {
    setRail((v) => {
      localStorage.setItem(RAIL_KEY, v ? '0' : '1');
      return !v;
    });
  };

  const handleLockMfa = async () => {
    try {
      await apiFetch('/api/panel/mfa/lock/', { method: 'POST' });
      setCode('');
      setErrorMsg('');
      setMfa((prev) => ({ ...prev, verified: false }));
      toast.info('Admin MFA qulflandi.');
    } catch {
      // ignore
    }
  };

  if (mfa.loading) {
    return (
      <div data-panel="superadmin" className="flex min-h-screen w-full items-center justify-center bg-background text-foreground">
        <div className="flex items-center gap-3 text-sm text-muted-foreground">
          <ShieldCheck className="size-5 animate-pulse text-[var(--accent-text)]" />
          <span>2-bosqichli MFA xavfsizlik holati tekshirilmoqda...</span>
        </div>
      </div>
    );
  }

  // Show recovery codes right after initial enrollment before entering panel
  if (mfa.recovery_codes && mfa.recovery_codes.length > 0) {
    return (
      <div data-panel="superadmin" className="flex min-h-screen w-full items-center justify-center bg-background p-4 text-foreground">
        <div className="w-full max-w-md rounded-xl border border-border bg-card p-6 shadow-2xl">
          <div className="mb-4 flex items-center gap-3">
            <div className="flex size-10 items-center justify-center rounded-xl bg-muted text-muted-foreground">
              <KeyRound className="size-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-foreground">Zaxira Kodlari (Recovery Codes)</h2>
              <p className="text-xs text-muted-foreground">Faqat bir marta ko&apos;rsatiladi — xavfsiz joyga saqlang</p>
            </div>
          </div>

          <div className="mb-4 grid grid-cols-2 gap-2 rounded-xl border border-border bg-muted p-4 font-mono text-sm text-foreground">
            {mfa.recovery_codes.map((rc) => (
              <div key={rc} className="rounded bg-muted/60 px-2.5 py-1.5 text-center tracking-wider">
                {rc}
              </div>
            ))}
          </div>

          <div className="flex gap-2">
            <Button
              type="button"
              variant="outline"
              className="flex-1 border-border bg-muted/60 text-foreground hover:bg-muted"
              onClick={() => {
                navigator.clipboard.writeText(mfa.recovery_codes?.join('\n') || '');
                setCopiedRecovery(true);
                toast.success('Zaxira kodlari nusxalandi!');
              }}
            >
              {copiedRecovery ? <Check className="mr-1.5 size-4 text-[var(--accent-text)]" /> : <Copy className="mr-1.5 size-4" />}
              Nusxa olish
            </Button>
            <Button
              type="button"
              className="flex-1 bg-primary text-primary-foreground hover:bg-primary/90"
              onClick={() => setMfa((prev) => ({ ...prev, verified: true, recovery_codes: undefined }))}
            >
              Panelga o&apos;tish
            </Button>
          </div>
        </div>
      </div>
    );
  }

  // Enrollment screen if admin hasn't configured TOTP MFA yet
  if (!mfa.enrolled) {
    return (
      <div data-panel="superadmin" className="flex min-h-screen w-full items-center justify-center bg-background p-4 text-foreground">
        <div className="w-full max-w-md rounded-xl border border-border bg-card p-6 shadow-2xl">
          <div className="mb-5 flex items-center gap-3">
            <div className="flex size-11 items-center justify-center rounded-xl bg-muted text-muted-foreground">
              <ShieldCheck className="size-6" />
            </div>
            <div>
              <h1 className="text-lg font-bold text-foreground">Boshqaruv paneli — 2-bosqichli MFA</h1>
              <p className="text-xs text-muted-foreground">Google Authenticator yoki 1Password ilovasini ulang</p>
            </div>
          </div>

          {mfa.qr_svg && (
            <div className="mb-4 flex flex-col items-center rounded-xl border border-border bg-white p-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={mfa.qr_svg} alt="TOTP QR Code" width={180} height={180} className="rounded-lg" />
            </div>
          )}

          {mfa.secret && (
            <div className="mb-4">
              <p className="mb-1.5 text-xs text-muted-foreground">Yoki maxfiy kalitni qo&apos;lda kiriting:</p>
              <div className="flex items-center justify-between gap-2 rounded-xl border border-border bg-muted px-3 py-2 font-mono text-sm tracking-widest text-[var(--accent-text)]">
                <span className="truncate">{mfa.secret}</span>
                <button
                  type="button"
                  onClick={() => {
                    navigator.clipboard.writeText(mfa.secret || '');
                    setCopiedSecret(true);
                    toast.success('Maxfiy kalit nusxalandi');
                  }}
                  className="rounded p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
                  title="Nusxa olish"
                >
                  {copiedSecret ? <Check className="size-4 text-[var(--accent-text)]" /> : <Copy className="size-4" />}
                </button>
              </div>
            </div>
          )}

          {errorMsg && (
            <div className="mb-4 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-xs font-medium text-rose-700 space-y-1">
              <p>{errorMsg}</p>
              <p className="text-[11px] text-rose-700/80">
                💡 Maslahat: Telefoningiz soati to&apos;g&apos;riligini tekshiring yoki Google Authenticator sozlamalaridan &quot;Vaqtni sinxronlash&quot; (Sync now) tugmasini bosing.
              </p>
            </div>
          )}

          <form onSubmit={handleEnrollSubmit} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-foreground/85">
                Authenticator ilovasidagi 6 xonali kodni kiriting:
              </label>
              <input
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                placeholder="000000"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                className="w-full rounded-xl border border-border bg-muted px-4 py-2.5 text-center font-mono text-lg tracking-[0.35em] text-foreground outline-none focus:border-[var(--accent)]"
                required
              />
            </div>

            <div className="flex items-center justify-between text-xs text-muted-foreground pb-1">
              <button
                type="button"
                onClick={() => fetchMfaStatus(true)}
                className="text-xs text-[var(--accent-text)] hover:underline inline-flex items-center gap-1 cursor-pointer"
                title="Yangi QR kod yaratish"
              >
                🔄 Yangi QR kod olish
              </button>
              <span className="text-[11px] opacity-70">30 soniyada yangilanadi</span>
            </div>

            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                className="border-border bg-muted/60 text-foreground/85 hover:bg-muted"
                onClick={() => router.push('/dashboard')}
              >
                Orqaga
              </Button>
              <Button
                type="submit"
                disabled={submitting || !code.trim()}
                className="flex-1 bg-primary text-primary-foreground hover:bg-primary/90"
              >
                {submitting ? 'Tekshirilmoqda...' : 'MFA ni faollashtirish'}
              </Button>
            </div>
          </form>
        </div>
      </div>
    );
  }

  // Verification screen when enrolled but current session is not verified
  if (!mfa.verified) {
    return (
      <div data-panel="superadmin" className="flex min-h-screen w-full items-center justify-center bg-background p-4 text-foreground">
        <div className="w-full max-w-md rounded-xl border border-border bg-card p-6 shadow-2xl">
          <div className="mb-5 flex items-center gap-3">
            <div className="flex size-11 items-center justify-center rounded-xl bg-muted text-muted-foreground">
              <Lock className="size-6" />
            </div>
            <div>
              <h1 className="text-lg font-bold text-foreground">Boshqaruv paneli: MFA tasdiqlash</h1>
              <p className="text-xs text-muted-foreground">
                Google Authenticator 6 xonali kodini yoki zaxira kodni kiriting
              </p>
            </div>
          </div>

          {errorMsg && (
            <div className="mb-4 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-xs font-medium text-rose-700">
              {errorMsg}
            </div>
          )}

          <form onSubmit={handleVerifySubmit} className="space-y-4">
            <div>
              <input
                type="text"
                autoComplete="one-time-code"
                placeholder="6 xonali TOTP yoki zaxira kod"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                className="w-full rounded-xl border border-border bg-muted px-4 py-3 text-center font-mono text-lg tracking-widest text-foreground outline-none focus:border-[var(--accent)]"
                autoFocus
                required
              />
            </div>

            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                className="border-border bg-muted/60 text-foreground/85 hover:bg-muted"
                onClick={() => router.push('/dashboard')}
              >
                Orqaga
              </Button>
              <Button
                type="submit"
                disabled={submitting || !code.trim()}
                className="flex-1 bg-primary text-primary-foreground hover:bg-primary/90"
              >
                {submitting ? 'Tasdiqlanmoqda...' : 'Tasdiqlash'}
              </Button>
            </div>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div data-panel="superadmin" className="flex min-h-screen w-full bg-background text-foreground">
      <aside className={cn('fixed inset-y-0 left-0 z-30 hidden border-r border-border bg-card transition-[width] lg:block',
        rail ? 'w-16' : 'w-60')}>
        <SidebarContent nav={nav} rail={rail} onLockMfa={handleLockMfa} />
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-black/70" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64 border-r border-border bg-card">
            <SidebarContent nav={nav} onNavigate={() => setMobileOpen(false)} onLockMfa={handleLockMfa} />
          </aside>
        </div>
      )}

      <div className={cn('flex min-w-0 flex-1 flex-col transition-[padding]', rail ? 'lg:pl-16' : 'lg:pl-60')}>
        <header className="sticky top-0 z-20 flex h-16 items-center gap-2 bg-background/85 px-4 backdrop-blur-md sm:px-8">
          <Button
            variant="ghost"
            size="icon"
            className="size-8 text-muted-foreground hover:text-foreground lg:hidden"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label="Menyu"
          >
            {mobileOpen ? <X className="size-4" /> : <Menu className="size-4" />}
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="hidden size-8 text-muted-foreground hover:text-foreground lg:inline-flex"
            onClick={toggleRail}
            aria-label={rail ? 'Menyuni kengaytirish' : "Menyuni yig'ish"}
            title={rail ? 'Menyuni kengaytirish' : "Menyuni yig'ish"}
          >
            {rail ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
          </Button>

          <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-sm">
            <Link href="/panel" className="shrink-0 text-muted-foreground hover:text-foreground">Panel</Link>
            {current && current.item.href !== '/panel' && (
              <>
                {current.mod.items.length > 1 && (
                  <>
                    <ChevronRight className="size-3.5 shrink-0 text-muted-foreground/60" />
                    <span className="hidden shrink-0 text-muted-foreground sm:inline">{current.mod.label}</span>
                    <ChevronRight className="hidden size-3.5 shrink-0 text-muted-foreground/60 sm:inline" />
                  </>
                )}
                {current.mod.items.length === 1 && <ChevronRight className="size-3.5 shrink-0 text-muted-foreground/60" />}
                <span aria-current="page" className="truncate font-medium text-foreground">{current.item.label}</span>
              </>
            )}
          </nav>

          <div className="ml-auto flex items-center gap-2">
            <button type="button" onClick={() => setPaletteOpen(true)}
              className="flex h-10 items-center gap-2 rounded-full border border-border bg-card px-4 text-sm text-muted-foreground shadow-sm transition-colors hover:text-foreground sm:min-w-56"
              aria-label="Qidirish (Ctrl+K)">
              <Search className="size-3.5" />
              <span className="hidden flex-1 text-left sm:inline">Qidirish…</span>
              <kbd className="hidden rounded-md bg-muted px-1.5 py-0.5 font-sans text-[10px] font-semibold text-muted-foreground sm:inline">Ctrl K</kbd>
            </button>
            <InboxBell />
          </div>
        </header>

        <main className="flex-1 px-4 pb-8 pt-2 sm:px-8">{children}</main>
        <ConfirmHost />
        <CommandPalette pages={paletteLinks(nav)} open={paletteOpen} onOpenChange={setPaletteOpen} />
      </div>
    </div>
  );
}
