'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  LayoutDashboard, FileCheck2, BookOpen, Gamepad2, Users, AlertTriangle,
  LogOut, ArrowLeft, Menu, X, ChevronRight, MessageSquareQuote, Sun, Moon, Swords,
} from 'lucide-react';
import { useAuthStore } from '@/lib/auth-store';
import { useTheme } from '@/hooks/useTheme';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { BrandMark } from '@/components/BrandMark';
import PremiumIcon, { type PremiumIconTone } from '@/components/ui/premium-icon';

/* O'qituvchi panelining karkasi — student kabineti bilan bir xil meros mavzusi:
   gradient fon, suzuvchi krem sidebar, shaffof header. Ranglar va yuzalar
   `pastel-theme.css` dagi "O'qituvchi paneli" bo'limida. */
type NavItem = { href: string; label: string; icon: typeof LayoutDashboard; tone?: PremiumIconTone };

const NAV_GROUPS: { label: string; items: NavItem[] }[] = [
  {
    label: 'Umumiy',
    items: [{ href: '/teacher', label: 'Dashboard', icon: LayoutDashboard, tone: 'sky' }],
  },
  {
    label: "Sinflar va o'quvchilar",
    items: [{ href: '/teacher/class', label: 'Mening sinfim', icon: Users, tone: 'emerald' }],
  },
  {
    label: 'Kontent',
    items: [
      { href: '/teacher/tests', label: 'Testlar', icon: FileCheck2, tone: 'purple' },
      { href: '/teacher/lessons', label: 'Darslar', icon: BookOpen, tone: 'cyan' },
      { href: '/teacher/games', label: "O'yinlar", icon: Gamepad2, tone: 'amber' },
    ],
  },
  {
    label: 'Baholash va analitika',
    items: [
      { href: '/teacher/surveys', label: 'Sharh va baholar', icon: MessageSquareQuote, tone: 'emerald' },
      { href: '/teacher/at-risk', label: 'Xavf tahlili', icon: AlertTriangle, tone: 'rose' },
    ],
  },
  {
    label: 'Jonli dars',
    items: [
      { href: '/teacher/battles', label: 'Sinf janglari', icon: Swords, tone: 'rose' },
    ],
  },
];

const ALL_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

function isActive(pathname: string, href: string) {
  return href === '/teacher' ? pathname === '/teacher' : pathname.startsWith(href);
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuthStore();

  return (
    <div className="ps-sb-inner flex h-full flex-col overflow-y-auto scrollbar-none px-3.5 py-5 text-card-foreground">
      <Link href="/teacher" onClick={onNavigate} className="group flex items-center gap-3 px-1.5">
        <span className="ps-sb-logo relative flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-tile border border-border transition-transform group-hover:scale-105">
          <BrandMark size={44} rounded="rounded-tile" />
        </span>
        <span className="flex min-w-0 flex-col">
          <span className="ps-sb-name truncate text-[15px] font-bold leading-tight tracking-[-0.02em] text-foreground">
            Ilm<span>Ildizi</span>
          </span>
          <span className="ps-sb-sub mt-0.5 truncate font-medium">O&apos;qituvchi paneli</span>
        </span>
      </Link>

      <nav className="mt-6 flex-1 space-y-5">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <p className="ps-sb-group px-3 font-bold uppercase">{group.label}</p>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const active = isActive(pathname, item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={onNavigate}
                    data-active={active ? 'true' : undefined}
                    aria-current={active ? 'page' : undefined}
                    className="ilm-nav-item relative flex items-center gap-2.5 py-1.5 text-[13px] transition-colors"
                  >
                    <PremiumIcon icon={item.icon} tone={item.tone || 'primary'} size="xs" solid />
                    <span className="truncate tracking-[-0.01em]">{item.label}</span>
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="mt-5 space-y-2.5">
        <Link
          href="/dashboard"
          onClick={onNavigate}
          className="tp-back flex h-10 items-center gap-2 px-4 text-[13px] font-semibold transition-colors"
        >
          <ArrowLeft className="size-4" />
          <span>Saytga qaytish</span>
        </Link>

        <div className="tp-user flex items-center gap-2.5 p-3">
          <Avatar className="size-9">
            <AvatarImage src={user?.avatar_url ?? undefined} alt="" />
            <AvatarFallback className="text-xs font-bold text-foreground">
              {(user?.first_name || user?.username || '?').slice(0, 2).toUpperCase()}
            </AvatarFallback>
          </Avatar>
          <div className="min-w-0 flex-1">
            <p className="truncate text-[13px] font-bold">{user?.first_name || user?.username}</p>
            <p className="tp-user-sub truncate text-[11px] font-medium">@{user?.username}</p>
          </div>
          <button
            type="button"
            className="tp-logout flex size-8 shrink-0 cursor-pointer items-center justify-center rounded-full transition-colors"
            title="Tizimdan chiqish"
            aria-label="Tizimdan chiqish"
            onClick={() => { logout(); router.push('/login'); }}
          >
            <LogOut className="size-4" />
          </button>
        </div>
      </div>
    </div>
  );
}

export default function TeacherShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const current = ALL_ITEMS.find((i) => isActive(pathname, i.href));
  const { isDark, toggleTheme } = useTheme();

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  return (
    <div data-panel="teacher" className="theme-pastel flex min-h-screen w-full text-foreground">
      {/* Desktop: gradient ustida suzuvchi krem sidebar */}
      <aside className="ps-shell ilm-sidebar fixed inset-y-0 left-0 z-30 hidden w-64 lg:block print:hidden">
        <SidebarContent />
      </aside>

      {/* Mobil drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
          <aside className="ps-shell ps-drawer absolute inset-y-0 left-0 w-72 max-w-[85vw] shadow-2xl">
            <SidebarContent onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col lg:pl-64">
        <header
          data-scrolled={scrolled ? 'true' : undefined}
          className="tp-topbar sticky top-0 z-20 flex h-[4.25rem] items-center justify-between gap-3 px-4 sm:px-7 print:hidden"
        >
          <div className="flex min-w-0 items-center gap-2.5">
            <button
              type="button"
              className="tp-pill flex cursor-pointer items-center justify-center lg:hidden"
              onClick={() => setMobileOpen((v) => !v)}
              aria-label="Menyu"
            >
              {mobileOpen ? <X className="size-4.5" /> : <Menu className="size-4.5" />}
            </button>

            <nav aria-label="Breadcrumb" className="tp-crumb flex min-w-0 items-center gap-1.5 text-[13px]">
              <Link href="/teacher" className="shrink-0 font-medium text-muted-foreground transition-colors hover:text-foreground">
                O&apos;qituvchi
              </Link>
              {current && current.href !== '/teacher' && (
                <>
                  <ChevronRight className="size-3.5 shrink-0 text-muted-foreground/60" />
                  <span className="truncate font-bold text-foreground">{current.label}</span>
                </>
              )}
            </nav>
          </div>

          <button
            type="button"
            onClick={toggleTheme}
            className="tp-pill flex cursor-pointer items-center justify-center"
            title={isDark ? "Yorug' rejimga o'tish" : "Qorong'u rejimga o'tish"}
            aria-label="Mavzuni almashtirish"
          >
            {isDark ? <Sun className="size-4.5" /> : <Moon className="size-4.5" />}
          </button>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 pb-12 pt-2 sm:px-7">
          {children}
        </main>
      </div>
    </div>
  );
}
