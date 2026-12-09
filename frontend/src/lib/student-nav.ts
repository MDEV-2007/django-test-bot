import { BarChart3, Brain, Crown, Flame, Landmark, LayoutDashboard, RotateCcw, ShoppingBag, Swords, Trophy, User, Users, type LucideIcon } from 'lucide-react';
import type { PremiumIconTone } from '@/components/ui/premium-icon';

/* Student navigatsiyasining yagona manbai. Sidebar (desktop/tablet) va MobileTabBar shu ro'yxatdan
   o'qiydi — ilgari har biri o'z nusxasini yuritar va "qaysi bo'lim faol" qoidalari
   bir-biridan farq qilib qolardi.

   Ikki hub (/learn, /community) bor: ular mavjud sahifalarni tab sifatida birlashtiradi.
   Eski to'g'ridan-to'g'ri yo'llar (/tests, /feed, /battles, ...) ishlashda davom etadi. */

export type StudentSectionId =
  | 'dashboard' | 'progress'
  | 'learn' | 'tests' | 'revision'
  | 'community' | 'battles' | 'leaderboard'
  | 'profile' | 'shop' | 'premium';

/** Hub segmenti: /learn?section=... yoki /community?section=... */
export type HubRef = { path: string; section: string };

export type StudentSection = {
  id: StudentSectionId;
  href: string;
  label: string;
  icon: LucideIcon;
  tone: PremiumIconTone;
  /** Shu yo'llar (va ularning ichki sahifalari) ochiq bo'lganda bo'lim faol. */
  prefixes: string[];
  /** Hub segmentlari; ?section= shu qiymatga teng bo'lganda bo'lim faol bo'ladi. */
  hubs?: HubRef[];
  featureKey?: string;
  /** Havola ustiga kelganda oldindan yuklanadigan GET so'rov. */
  api?: string;
  badge?: string;
};

export const STUDENT_SECTIONS: StudentSection[] = [
  {
    id: 'dashboard', href: '/dashboard', label: 'Bosh sahifa', icon: LayoutDashboard, tone: 'sky',
    prefixes: ['/dashboard'], api: '/api/dashboard/home/',
  },
  {
    id: 'progress', href: '/progress', label: 'Statistika', icon: BarChart3, tone: 'purple',
    prefixes: ['/progress', '/analytics'], api: '/api/analytics/',
  },
  {
    id: 'learn', href: '/learn?section=study', label: "O'rganish", icon: Brain, tone: 'amber',
    hubs: [{ path: '/learn', section: 'study' }],
    // Hub + hub ichidagi chuqurroq sahifalar (fokus, flashcards, kutubxona, mentor, o'yinlar ...).
    prefixes: ['/learn', '/study', '/learning', '/library', '/mentor', '/flashcards', '/games', '/sprint', '/dtm-test', '/milliy-sertifikat', '/onboarding'],
    featureKey: 'learning',
  },
  {
    id: 'tests', href: '/learn?section=tests', label: 'Sinovlar', icon: Landmark, tone: 'purple', badge: 'BMB',
    prefixes: ['/tests'], hubs: [{ path: '/learn', section: 'tests' }], featureKey: 'tests',
  },
  {
    // Xatolar daftari /tests/* ostida, lekin takrorlash bo'limiga tegishli.
    id: 'revision', href: '/tests/revision', label: 'Takrorlash', icon: RotateCcw, tone: 'amber',
    prefixes: ['/tests/revision', '/tests/mistakes', '/review'], hubs: [{ path: '/learn', section: 'revision' }], featureKey: 'learning',
  },
  {
    id: 'community', href: '/community', label: 'Hamjamiyat', icon: Users, tone: 'rose',
    prefixes: ['/community', '/feed', '/reels'], hubs: [{ path: '/community', section: 'feed' }], api: '/api/learning/feed/',
  },
  {
    id: 'battles', href: '/community?section=arena', label: 'Arena', icon: Swords, tone: 'rose', badge: 'Live',
    prefixes: ['/battles'], hubs: [{ path: '/community', section: 'arena' }], featureKey: 'battles',
  },
  {
    id: 'leaderboard', href: '/community?section=leaderboard', label: 'Reyting', icon: Trophy, tone: 'gold',
    prefixes: ['/leaderboard'], hubs: [{ path: '/community', section: 'leaderboard' }],
  },
  {
    id: 'profile', href: '/profile', label: 'Profil', icon: User, tone: 'sky',
    prefixes: ['/profile', '/faq'],
  },
  {
    id: 'shop', href: '/shop', label: "Do'kon", icon: ShoppingBag, tone: 'gold',
    prefixes: ['/shop'],
  },
  {
    id: 'premium', href: '/premium', label: 'VIP Obuna', icon: Crown, tone: 'gold',
    prefixes: ['/premium'],
  },
];

const SECTION_BY_ID = Object.fromEntries(STUDENT_SECTIONS.map((s) => [s.id, s])) as Record<StudentSectionId, StudentSection>;

export function studentSection(id: StudentSectionId): StudentSection {
  return SECTION_BY_ID[id];
}

/** Desktop/tablet sidebar guruhlari (SPEC §3.3). VIP alohida kartada turadi. */
export const SIDEBAR_GROUPS: { label: string; items: StudentSectionId[] }[] = [
  { label: 'Asosiy', items: ['dashboard', 'progress'] },
  { label: "Ta'lim", items: ['learn', 'tests', 'revision'] },
  { label: 'Jamoa', items: ['community', 'battles', 'leaderboard'] },
  { label: 'Shaxsiy', items: ['profile', 'shop'] },
];

/** Joriy yo'l qaysi bo'limga tegishli. Eng uzun mos prefiks yutadi, shuning uchun
 *  `/tests/revision` Sinovlar emas, Takrorlash bo'limini yoqadi. */
/** Hub yo'llari va ularning standart segmenti (?section= yo'q bo'lganda). */
const HUB_DEFAULTS: Record<string, string> = { '/learn': 'tests', '/community': 'feed' };

export function activeStudentSection(pathname: string, search = ''): StudentSectionId | null {
  const defaultSeg = HUB_DEFAULTS[pathname];
  if (defaultSeg) {
    const seg = new URLSearchParams(search).get('section') || defaultSeg;
    const hit = STUDENT_SECTIONS.find((s) => s.hubs?.some((h) => h.path === pathname && h.section === seg));
    if (hit) return hit.id;
  }
  let best: { id: StudentSectionId; length: number } | null = null;
  for (const section of STUDENT_SECTIONS) {
    for (const prefix of section.prefixes) {
      const matches = pathname === prefix || pathname.startsWith(`${prefix}/`);
      if (matches && (!best || prefix.length > best.length)) best = { id: section.id, length: prefix.length };
    }
  }
  return best ? best.id : null;
}
