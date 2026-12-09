import { BarChart3, Brain, Crown, Flame, Landmark, LayoutDashboard, Swords, User, type LucideIcon } from 'lucide-react';
import type { PremiumIconTone } from '@/components/ui/premium-icon';

/* Student navigatsiyasining yagona manbai. Sidebar (desktop) va MobileTabBar shu ro'yxatdan
   o'qiydi — ilgari har biri o'z nusxasini yuritar va "qaysi bo'lim faol" qoidalari
   bir-biridan farq qilib qolardi. */

export type StudentSectionId = 'dashboard' | 'progress' | 'tests' | 'study' | 'feed' | 'battles' | 'profile' | 'premium';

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
    id: 'tests', href: '/tests', label: 'Sinovlar', icon: Landmark, tone: 'purple', badge: 'BMB',
    prefixes: ['/tests', '/sprint', '/dtm-test', '/milliy-sertifikat', '/onboarding'], featureKey: 'tests',
  },
  {
    id: 'study', href: '/study', label: "O'rganish", icon: Brain, tone: 'amber',
    // Xatolar daftari /tests/* ostida, lekin O'rganish bo'limiga tegishli.
    prefixes: ['/study', '/learning', '/library', '/mentor', '/flashcards', '/games', '/tests/revision', '/tests/mistakes'],
    featureKey: 'learning',
  },
  {
    id: 'feed', href: '/feed', label: 'Hamjamiyat', icon: Flame, tone: 'rose',
    prefixes: ['/feed', '/reels'], api: '/api/learning/feed/',
  },
  {
    id: 'battles', href: '/battles', label: 'Arena', icon: Swords, tone: 'rose', badge: 'Live',
    prefixes: ['/battles', '/leaderboard'], featureKey: 'battles',
  },
  {
    id: 'profile', href: '/profile', label: 'Profil', icon: User, tone: 'sky',
    prefixes: ['/profile', '/shop'],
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

/** Joriy yo'l qaysi bo'limga tegishli. Eng uzun mos prefiks yutadi, shuning uchun
 *  `/tests/revision` Sinovlar emas, O'rganish bo'limini yoqadi. */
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
