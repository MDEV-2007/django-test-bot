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

export type StudentSection = {
  id: StudentSectionId;
  href: string;
  label: string;
  icon: LucideIcon;
  tone: PremiumIconTone;
  /** Shu yo'llar (va ularning ichki sahifalari) ochiq bo'lganda bo'lim faol. */
  prefixes: string[];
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
    id: 'learn', href: '/learn', label: "O'rganish", icon: Brain, tone: 'amber',
    // Hub + hub ichidagi chuqurroq sahifalar (fokus, flashcards, kutubxona, mentor, o'yinlar ...).
    prefixes: ['/learn', '/study', '/learning', '/library', '/mentor', '/flashcards', '/games', '/sprint', '/dtm-test', '/milliy-sertifikat', '/onboarding'],
    featureKey: 'learning',
  },
  {
    id: 'tests', href: '/tests', label: 'Sinovlar', icon: Landmark, tone: 'purple', badge: 'BMB',
    prefixes: ['/tests'], featureKey: 'tests',
  },
  {
    // Xatolar daftari /tests/* ostida, lekin takrorlash bo'limiga tegishli.
    id: 'revision', href: '/tests/revision', label: 'Takrorlash', icon: RotateCcw, tone: 'amber',
    prefixes: ['/tests/revision', '/tests/mistakes', '/review'], featureKey: 'learning',
  },
  {
    id: 'community', href: '/community', label: 'Hamjamiyat', icon: Users, tone: 'rose',
    prefixes: ['/community', '/feed', '/reels'], api: '/api/learning/feed/',
  },
  {
    id: 'battles', href: '/battles', label: 'Arena', icon: Swords, tone: 'rose', badge: 'Live',
    prefixes: ['/battles'], featureKey: 'battles',
  },
  {
    id: 'leaderboard', href: '/leaderboard', label: 'Reyting', icon: Trophy, tone: 'gold',
    prefixes: ['/leaderboard'],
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
export function activeStudentSection(pathname: string): StudentSectionId | null {
  let best: { id: StudentSectionId; length: number } | null = null;
  for (const section of STUDENT_SECTIONS) {
    for (const prefix of section.prefixes) {
      const matches = pathname === prefix || pathname.startsWith(`${prefix}/`);
      if (matches && (!best || prefix.length > best.length)) best = { id: section.id, length: prefix.length };
    }
  }
  return best ? best.id : null;
}
