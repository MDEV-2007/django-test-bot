'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Trophy, BookOpen, Brain, RotateCcw, Gauge, Target, Sparkles, Shuffle, type LucideIcon } from 'lucide-react';
import { toast } from 'sonner';
import { useAuthStore } from '@/lib/auth-store';
import { useApiQuery } from '@/lib/api-cache';
import ScoreTrendCard, { type RecentTest } from '@/components/dashboard/ScoreTrendCard';
import { apiFetch } from '@/lib/api-client';
import Celebration from '@/components/student/Celebration';
import DailyChestModal, { DailyChestStatus } from '@/components/student/DailyChestModal';
import ModernAppLayout from '@/components/layout/ModernAppLayout';
import MagneticLoopCard from '@/components/dashboard/MagneticLoopCard';
import { HomeTabs } from '@/components/feed/CommunityTabs';
import GuidedTour, { type TourStep } from '@/components/tour/GuidedTour';

const HOME_TOUR: TourStep[] = [
  { target: 'home-hero', title: 'IlmIldizi ga xush kelibsiz!', body: "Bu — bosh sahifa. Bu yerda darajangiz, kunlik seriyangiz va asosiy harakatlar bir joyda ko'rinadi. Keling, tez aylanib chiqamiz." },
  { target: 'nav-menu', title: 'Asosiy menyu', body: "Sayt bo'limlari shu yerda: Sinovlar (testlar), O'rganish va Hamjamiyat (Arena va reyting ham shu yerda). Istalgan paytda shu yerdan o'tasiz." },
  { target: 'home-tests', title: 'Test turini tanlang', body: "Boshlash uchun shu yerdan test turini tanlang: to'liq imtihon, 3 daqiqalik tezkor test, imtihon mashqi yoki kunlik musobaqa." },
  { target: 'home-trend', title: 'Natijalaringiz grafigi', body: "Oxirgi 10 ta testingiz balli chiziq bo'lib chiziladi. O'sayotganingizni shu yerdan kuzatasiz." },
  { target: 'profile-rail', title: 'Sizning profilingiz', body: "Ism, daraja va XP shu yerda. Pastroqda seriya, kunlik marafon, postlaringiz va buyumlaringiz bor. Profilni tahrirlash ham shu yerda." },
  { target: 'home-tasks', title: 'Kunlik vazifalar', body: "Har kuni 3 ta vazifa beriladi. Bajarsangiz qo'shimcha XP olasiz va seriyangiz uzilmaydi." },
  { target: 'home-upcoming', title: 'Kelayotgan mock testlar', body: "Respublika miqyosidagi jonli mock testlar jadvali. Ro'yxatdan o'ting va barcha o'quvchilar bilan birga topshiring." },
];
import KnowledgeMapCard, { type KnowledgeMap } from '@/components/dashboard/KnowledgeMapCard';
import DailyPlanCard from '@/components/dashboard/DailyPlanCard';
import { useFeatureFlags } from '@/lib/features';
import { TUTOR_FLAG } from '@/lib/tutor';
import NotificationsPanel from '@/components/NotificationsPanel';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import { Card } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { greeting } from '@/components/design/kit';
import {
  InView,
  PastelHero,
  StatBento,
  MissionsCard,
  UpcomingCard,
  TestModes,
  ChestReadyBanner,
  NextSteps,
  type Recommendation,
} from '@/components/dashboard/pastel/PastelSections';

type DashboardData = {
  profile: {
    username: string;
    first_name: string;
    last_name: string;
    avatar_url: string;
    xp: number;
    level: number;
    coins: number;
    streak: number;
    last_active_date?: string | null;
    elo_rating: number;
    next_level_xp: number;
    is_premium: boolean;
    estimated_dtm_score?: number | null;
  };
  xp_progress: number;
  freeze_count: number;
  /** Shu o'quvchi bugun javob bergan savollar soni. */
  answered_today?: number;
  my_rank?: number;
  weak_review: { topic_title: string; times_wrong: number; days_ago: number } | null;
  missions: {
    title: string;
    description: string;
    xp_reward: number;
    coin_reward: number;
    current_count: number;
    target_count: number;
    is_completed: boolean;
    action_type?: string;
  }[];
  recent_attempts: {
    id: number;
    test_title: string;
    score: number | null;
    completed_at: string | null;
    time_spent_display: string;
  }[];
  suggested_topic: { id: number; title: string; description: string; reason?: string; subject_name?: string; priority?: string } | null;
  selected_subject: { id: number; name: string } | null;
  upcoming_mocks?: {
    id: number;
    title: string;
    subject?: string;
    subject_name?: string;
    scheduled_at: string | null;
    duration_minutes: number;
    question_count?: number;
    participants_count?: number;
    is_premium?: boolean;
    price?: number;
    prize_description?: string;
    is_unlocked?: boolean;
    registration_id?: string | null;
    registration_status?: string;
    lifecycle_state?: string;
    is_live?: boolean;
  }[];
  unread_notifications_count?: number;
  daily_chest?: DailyChestStatus;
  /** Learning Intelligence; faqat funksiya yoqilganda keladi. */
  knowledge_map?: KnowledgeMap;
  next_action?: NextAction;
};

/** Next Best Action (backend: intelligence/nba.py). */
type NextAction = {
  id: number;
  action_type: 'revision' | 'diagnostic' | 'practice' | 'new_topic' | 'mixed';
  target_topic: { id: number; title: string; subject_id: number | null } | null;
  reason: string;
  expected_duration_s: number;
  question_count: number | null;
  model_version: string;
};

const NEXT_ACTION_UI: Record<NextAction['action_type'], { icon: LucideIcon; tag: string; title: string }> = {
  revision: { icon: RotateCcw, tag: 'Takrorlash', title: 'Xatolarni takrorlash' },
  diagnostic: { icon: Gauge, tag: 'Diagnostika', title: 'Qisqa diagnostika' },
  practice: { icon: Target, tag: 'Mustahkamlash', title: 'Maqsadli mashq' },
  new_topic: { icon: Sparkles, tag: 'Yangi mavzu', title: 'Yangi mavzu' },
  mixed: { icon: Shuffle, tag: 'Aralash', title: 'Aralash mashq' },
};

function nextActionHref(a: NextAction, subjectId?: number | null): string {
  const t = a.target_topic;
  const count = a.question_count ?? 10;
  switch (a.action_type) {
    case 'revision':
      return '/tests/revision';
    case 'diagnostic':
      return t ? `/dashboard/diagnostic?subject_id=${t.subject_id ?? subjectId ?? ''}` : '/dashboard/diagnostic';
    case 'new_topic':
      return '/study';
    case 'mixed':
      return `/sprint?autostart=true&subject=${subjectId ?? 'all'}&count=${count}`;
    default:
      return t
        ? `/sprint?autostart=true&subject=${t.subject_id ?? subjectId ?? 'all'}&topic_id=${t.id}&count=${count}`
        : '/sprint';
  }
}

type AnalyticsData = { accuracy: number; total_tests: number; avg_score: number; recent?: RecentTest[] };

type LeaderboardData = { my_rank: number };

/* Bir martalik havola parametrlari: o'qilgach URL'dan olib tashlanadi, aks holda sahifa
   ma'lumoti fonda yangilanganda yopilgan modal qayta ochilib qolardi. */
const ONE_SHOT_PARAMS = ['buddy', 'open_buddy', 'open_chest', 'notifications'];

function DashboardSkeleton() {
  return (
    <div className="theme-pastel min-h-screen p-4 sm:p-8 lg:pl-72">
      <div className="mx-auto max-w-[1180px] xl:max-w-none space-y-5">
        <div className="space-y-3">
          <Skeleton className="h-7 w-40 rounded-full bg-white/40" />
          <Skeleton className="h-14 w-3/5 rounded-3xl bg-white/40" />
          <Skeleton className="h-11 w-64 rounded-full bg-white/40" />
        </div>
        <Skeleton className="h-64 rounded-card bg-white/40" />
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-12">
          <Skeleton className="col-span-2 h-48 rounded-card bg-white/40 lg:col-span-4" />
          <Skeleton className="h-48 rounded-card bg-white/40 lg:col-span-3" />
          <Skeleton className="h-48 rounded-card bg-white/40 lg:col-span-3" />
          <Skeleton className="col-span-2 h-48 rounded-card bg-white/40 lg:col-span-2" />
        </div>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const router = useRouter();
  const { isEnabled: isFeatureEnabled } = useFeatureFlags();
  const { access, authReady } = useAuthStore();

  const { data, error, refresh } = useApiQuery<DashboardData>('/api/dashboard/home/');
  const { data: stats } = useApiQuery<AnalyticsData>(access ? '/api/analytics/' : null);
  // O'rin endi /api/dashboard/home/ ichida keladi. Leaderboard so'rovi faqat eski
  // (hali yangilanmagan) backend uchun zaxira.
  const needsRankFallback = Boolean(access && data && data.my_rank === undefined);
  const { data: lbData } = useApiQuery<LeaderboardData>(needsRankFallback ? '/api/leaderboard/' : null);

  const [showNotifications, setShowNotifications] = useState(false);
  const [unreadCount, setUnreadCount] = useState<number>(0);
  const [chestModalOpen, setChestModalOpen] = useState(false);
  const [chestStatus, setChestStatus] = useState<DailyChestStatus | null>(null);
  const [buddyRequest, setBuddyRequest] = useState<{ code?: string } | null>(null);
  const [startingMistakesTest, setStartingMistakesTest] = useState(false);
  // Mobilda birinchi ekranda faqat salom + bitta asosiy qadam (audit UX-01); qolgani shu tugma ortida.
  const [showMore, setShowMore] = useState(false);
  // Tavsiya natijasi bir marta yuboriladi (backend ham faqat birinchisini saqlaydi).
  const feedbackSent = useRef<number | null>(null);

  // Havola parametrlari bir marta o'qiladi:
  //   ?buddy=<KOD>      — do'stning taklif havolasi (t.me/<bot>?startapp=buddy_<KOD>)
  //   ?open_buddy=1     — Do'stlik Zanjiri modalini ochish
  //   ?open_chest=1     — kunlik sandiq modali
  //   ?notifications=1  — bildirishnomalar paneli
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (!ONE_SHOT_PARAMS.some((k) => params.has(k))) return;

    const code = params.get('buddy')?.trim();
    if (code) setBuddyRequest({ code });
    else if (params.get('open_buddy') === '1') setBuddyRequest({});
    if (params.get('open_chest') === '1') setChestModalOpen(true);
    if (params.get('notifications') === '1') setShowNotifications(true);

    ONE_SHOT_PARAMS.forEach((k) => params.delete(k));
    const rest = params.toString();
    window.history.replaceState(null, '', window.location.pathname + (rest ? `?${rest}` : ''));
  }, []);

  useEffect(() => {
    if (!data) return;
    if (data.daily_chest) setChestStatus(data.daily_chest);
    if (typeof data.unread_notifications_count === 'number') setUnreadCount(data.unread_notifications_count);
    if (data.profile) {
      const current = useAuthStore.getState().user;
      if (current) useAuthStore.getState().setUser({ ...current, ...data.profile });
    }
  }, [data]);

  useEffect(() => {
    if (authReady && !access) router.push('/login');
  }, [authReady, access, router]);

  const closeNotifications = useCallback(() => setShowNotifications(false), []);
  const toggleNotifications = useCallback(() => setShowNotifications((v) => !v), []);

  const handleStartMistakesTest = async () => {
    if (startingMistakesTest) return;
    setStartingMistakesTest(true);
    try {
      const res = await apiFetch<{ attempt_id?: number; error?: string }>('/api/tests/start-mistakes/', {
        method: 'POST',
        body: JSON.stringify({}),
      });
      if (res?.attempt_id) {
        toast.success('Xatolar ustida ishlash testi boshlandi!');
        router.push(`/tests/${res.attempt_id}`);
      } else if (res?.error) {
        toast.info(res.error);
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Xatolar ustida ishlash testini boshlab bo'lmadi");
    } finally {
      setStartingMistakesTest(false);
    }
  };

  if (error && !data) {
    return (
      <div className="min-h-screen bg-[var(--bg-page)] p-6 flex items-center justify-center">
        <Card className="max-w-md space-y-4 rounded-2xl border-destructive/30 bg-destructive/10 p-6 text-sm text-destructive">
          <p>{error}</p>
          <Button variant="outline" onClick={() => refresh()}>
            Qayta urinish
          </Button>
        </Card>
      </div>
    );
  }

  if (!data) return <DashboardSkeleton />;

  const p = data.profile;
  const firstName = p.first_name || p.username;
  const missions = data.missions || [];
  const remainingMissions = missions.filter((m) => !m?.is_completed).length;
  const recentAttempts = data.recent_attempts || [];
  const isNewUser = recentAttempts.length === 0;

  const heroLine = isNewUser
    ? "Birinchi testingizni yeching — darajangiz, zaif mavzularingiz va ilk seriyangiz shu yerda paydo bo'ladi."
    : remainingMissions > 0
      ? `Bugun yana ${remainingMissions} ta vazifa qoldi. Bajarib, seriyani saqlang.`
      : 'Bugungi barcha vazifalar bajarildi — ajoyib!';

  const nextAction = data.next_action;
  const tutorEnabled = isFeatureEnabled(TUTOR_FLAG);
  const sendFeedback = (outcome: 'accepted' | 'skipped') => {
    if (!nextAction || feedbackSent.current === nextAction.id) return;
    feedbackSent.current = nextAction.id;
    apiFetch(`/api/dashboard/recommendations/${nextAction.id}/feedback/`, {
      method: 'POST',
      body: JSON.stringify({ outcome }),
    }).catch(() => {});
  };
  const skipNextAction = nextAction ? () => sendFeedback('skipped') : undefined;

  const recommendations: Recommendation[] = [];
  if (nextAction) {
    const ui = NEXT_ACTION_UI[nextAction.action_type];
    recommendations.push({
      href: nextActionHref(nextAction, data.selected_subject?.id),
      onSelect: () => sendFeedback('accepted'),
      icon: ui.icon,
      title: nextAction.target_topic?.title ?? ui.title,
      meta: `${nextAction.reason} · ~${Math.max(1, Math.round(nextAction.expected_duration_s / 60))} daq`,
      tag: ui.tag,
    });
  }
  // Next Best Action bo'lsa, eski "zaif mavzu" kartalari uning o'rnini egallamaydi.
  if (!nextAction && data.weak_review) {
    recommendations.push({
      onClick: handleStartMistakesTest,
      icon: Brain,
      title: `Takrorlash: ${data.weak_review.topic_title}`,
      meta: `${data.weak_review.times_wrong} marta xato · ${data.weak_review.days_ago} kun oldin`,
      tag: 'Tavsiya',
    });
  }
  if (!nextAction && data.suggested_topic) {
    recommendations.push({
      href: '/study',
      icon: BookOpen,
      title: data.suggested_topic.title,
      meta: data.suggested_topic.reason || data.suggested_topic.subject_name || data.selected_subject?.name || "O'qish",
      tag: data.suggested_topic.priority === 'weakness' ? 'Mustahkamlash' : 'Keyingi dars',
    });
  }
  recommendations.push({
    href: '/battles',
    onSelect: skipNextAction,
    icon: Trophy,
    title: 'Arenada raqib bilan bellashish',
    meta: `1v1 · ELO ${p.elo_rating}`,
    tag: 'Bellashuv',
  });

  return (
    <ModernAppLayout
      variant="pastel"
      user={{ ...p, freeze_count: data.freeze_count }}
      unreadCount={unreadCount}
      onNotificationsClick={toggleNotifications}
      buddyRequest={buddyRequest}
    >
      <Celebration level={p.level || 1} streak={p.streak || 0} completedAttempts={recentAttempts.length} />
      <GuidedTour id="home" steps={HOME_TOUR} />

      <div className="mx-auto w-full max-w-[1180px] xl:max-w-none space-y-5 sm:space-y-6 overflow-x-clip">
        <HomeTabs active="dashboard" className="w-full sm:w-auto" />
        {/* 1. Compact greeting + CTA */}
        <PastelHero
          greeting={greeting()}
          firstName={firstName}
          level={p.level}
          isPremium={p.is_premium}
          heroLine={heroLine}
          isNewUser={isNewUser}
          dtmScore={p.estimated_dtm_score}
          answeredToday={data.answered_today}
          elo={p.elo_rating}
        />

        {/* 2. Asosiy qadam: Next Best Action (u har yuklanishda "ko'rsatildi" deb yoziladi) */}
        <InView>
          <NextSteps
            items={recommendations}
            busy={startingMistakesTest}
            lastAttempt={recentAttempts[0] ?? null}
          />
        </InView>

        {chestStatus?.can_claim && (
          <InView>
            <ChestReadyBanner onOpenChest={() => setChestModalOpen(true)} />
          </InView>
        )}

        <Button
          type="button"
          variant="outline"
          onClick={() => setShowMore((v) => !v)}
          aria-expanded={showMore}
          aria-controls="dashboard-more"
          className="h-11 w-full rounded-full xl:hidden"
        >
          {showMore ? "Kamroq ko'rsatish" : "Testlar, statistika va vazifalar"}
        </Button>

        <div id="dashboard-more" className={cn(showMore ? 'block' : 'hidden', 'space-y-5 sm:space-y-6 xl:block')}>
        {/* 3. Barcha test turlari */}
        <InView>
          <TestModes />
        </InView>

        {/* Ildiz AI: bugungi shaxsiy reja (feature flag bilan) */}
        {tutorEnabled && (
          <InView>
            <DailyPlanCard />
          </InView>
        )}

        {/* Desktopda (xl+) bular o'ng profil ustunida */}
        <div className="space-y-5 sm:space-y-6 xl:hidden">
        {/* 3. Ko'rsatkichlar */}
        <StatBento
          streak={p.streak}
          freezeCount={data.freeze_count}
          xp={p.xp}
          coins={p.coins}
          accuracy={stats?.accuracy}
          totalTests={stats?.total_tests}
          avgScore={stats?.avg_score}
          rank={data.my_rank ?? lbData?.my_rank}
        />

        {/* 4. Kunlik vazifalar + yaqin mock testlar */}
        <div className="grid grid-cols-1 gap-4 sm:gap-5 lg:grid-cols-12 xl:hidden">
          <InView className="lg:col-span-7">
            <MissionsCard missions={missions} />
          </InView>
          <InView className="lg:col-span-5" delay={0.08}>
            <UpcomingCard mocks={data.upcoming_mocks || []} />
          </InView>
        </div>
        </div>

        <InView>
          <ScoreTrendCard recent={stats?.recent} />
        </InView>

        {/* 5. Bugungi marafon + hudud */}
        <InView className="space-y-5 sm:space-y-6 xl:hidden">
          <MagneticLoopCard userName={firstName} userStreak={p.streak} />
        </InView>

        {/* Desktopda (xl+) vazifalar va mock testlar eng pastda */}
        <div className="hidden grid-cols-12 gap-5 xl:grid">
          <InView className="col-span-7">
            <MissionsCard missions={missions} />
          </InView>
          <InView className="col-span-5" delay={0.08}>
            <UpcomingCard mocks={data.upcoming_mocks || []} />
          </InView>
        </div>
        </div>
      </div>

      <NotificationsPanel open={showNotifications} onClose={closeNotifications} onUnreadChange={setUnreadCount} />

      <DailyChestModal
        isOpen={chestModalOpen}
        onClose={() => setChestModalOpen(false)}
        initialStatus={chestStatus}
        onClaimSuccess={() => {
          setChestStatus((prev) => (prev ? { ...prev, can_claim: false } : null));
        }}
      />
    </ModernAppLayout>
  );
}
