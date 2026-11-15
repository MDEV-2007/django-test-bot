'use client';

import { useEffect, useState, useRef } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import {
  Clock, Award, Bell, ArrowRight, ShieldCheck, CheckCircle2,
  AlertCircle, Share2, HelpCircle, FileText, ChevronLeft,
  Flame, Sparkles, Check, Send, Users
} from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import { useAuthStore } from '@/lib/auth-store';
import { soundFX } from '@/lib/soundFX';
import { celebrate } from '@/lib/confetti';
import AppShell from '@/components/AppShell';
import BrandLoader from '@/components/BrandLoader';
import Reveal from '@/components/motion/Reveal';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import ShareTestModal from '@/components/teacher/ShareTestModal';

type MockLobbyData = {
  id: number;
  title: string;
  description: string;
  subject: string;
  subject_slug: string;
  category: string;
  duration_minutes: number;
  questions_count: number;
  is_live_mock: boolean;
  scheduled_at: string | null;
  server_now: string;
  is_reminded: boolean;
  remind_users_count?: number;
  waiting_participants_count?: number;
  has_active_attempt: boolean;
  active_attempt_id: number | null;
  has_completed: boolean;
  completed_attempt_id: number | null;
  completed_score: number | null;
  is_premium?: boolean;
  price?: number;
  prize_description?: string;
  is_unlocked?: boolean;
  can_use_mock_credit?: boolean;
  sponsor_name?: string | null;
  is_started?: boolean;
  is_ended?: boolean;
  can_start?: boolean;
  lifecycle_state?: string;
  plan_id?: number | null;
  checkout_url?: string | null;
  confirmed_participants_count?: number;
  registration?: {
    id: number;
    registration_id: string;
    full_name: string;
    phone: string;
    region: string;
    status: string;
    prize_status: string;
    prize_title: string;
    prize_amount: number;
    payment_id: number | null;
    payment_status: string | null;
  } | null;
};

type LeaderboardRow = {
  rank: number | null;
  attempt_id: number;
  student_name: string;
  region: string;
  registration_id: string | null;
  score: number;
  correct_answers: number;
  wrong_answers: number;
  total_questions: number;
  duration_str: string;
  is_disqualified: boolean;
  prize_status: string;
  prize_title: string;
  is_me: boolean;
};

type LeaderboardPayload = {
  test_id: number;
  test_title: string;
  subject: string;
  prize_description: string;
  total_completed: number;
  my_rank: number | null;
  results: LeaderboardRow[];
};

type GradingItem = {
  score: string;
  percent?: string;
  grade: string;
  label: string;
  tone: string;
};

const MILLIY_GRADING_SCALE: GradingItem[] = [
  { score: '65 – 70 ball', percent: '93 – 100%', grade: 'A+', label: "Oltin (100% OTM Imtiyozi)", tone: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400' },
  { score: '60 – 64.9 ball', percent: '86 – 92.9%', grade: 'A', label: "A'lo daraja", tone: 'border-teal-500/40 bg-teal-500/10 text-teal-600 dark:text-teal-400' },
  { score: '55 – 59.9 ball', percent: '78 – 85.9%', grade: 'B+', label: 'Juda yaxshi', tone: 'border-sky-500/40 bg-sky-500/10 text-sky-600 dark:text-sky-400' },
  { score: '50 – 54.9 ball', percent: '71 – 77.9%', grade: 'B', label: 'Yaxshi natija', tone: 'border-amber-500/40 bg-amber-500/10 text-amber-600 dark:text-amber-400' },
  { score: '46 – 49.9 ball', percent: '65 – 70.9%', grade: 'C+', label: "Qoniqarli", tone: 'border-orange-500/40 bg-orange-500/10 text-orange-600 dark:text-orange-400' },
  { score: '42 – 45.9 ball', percent: '60 – 64.9%', grade: 'C', label: "O'tish darajasi", tone: 'border-yellow-500/40 bg-yellow-500/10 text-yellow-600 dark:text-yellow-400' },
  { score: '0 – 41.9 ball', percent: '0 – 59.9%', grade: '—', label: 'Sertifikatsiz', tone: 'border-rose-500/30 bg-rose-500/10 text-rose-600 dark:text-rose-400' },
];

const CEFR_GRADING_SCALE: GradingItem[] = [
  { score: '65 – 75 ball', percent: '86 – 100%', grade: 'C1', label: "Ilg'or (Advanced)", tone: 'border-violet-500/40 bg-violet-500/15 text-violet-600 dark:text-violet-300' },
  { score: '50 – 64.9 ball', percent: '67 – 85.9%', grade: 'B2', label: "Mustaqil (OTM Imtiyoz)", tone: 'border-blue-500/40 bg-blue-500/15 text-blue-600 dark:text-blue-300' },
  { score: '35 – 49.9 ball', percent: '47 – 66.9%', grade: 'B1', label: "Ostonaviy (Threshold)", tone: 'border-teal-500/40 bg-teal-500/15 text-teal-600 dark:text-teal-300' },
  { score: '20 – 34.9 ball', percent: '27 – 46.9%', grade: 'A2', label: "Boshlang'ich (Waystage)", tone: 'border-amber-500/40 bg-amber-500/15 text-amber-600 dark:text-amber-300' },
  { score: '0 – 19.9 ball', percent: '0 – 26.9%', grade: '—', label: 'Sertifikat berilmaydi', tone: 'border-rose-500/30 bg-rose-500/10 text-rose-600 dark:text-rose-400' },
];

function getScheduledClock(dateStr: string | null | undefined): string {
  if (!dateStr) return '';
  try {
    const match = dateStr.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
    if (match) {
      return `${match[4]}:${match[5]}`;
    }
    const d = new Date(dateStr);
    if (!isNaN(d.getTime())) {
      return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
    }
  } catch {
    // ignore
  }
  return '';
}

function formatScheduledTime(dateStr: string | null | undefined): string {
  if (!dateStr) return '';
  try {
    const match = dateStr.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
    let year: number, month: number, day: number, hour: number, minute: number;

    if (match) {
      year = parseInt(match[1], 10);
      month = parseInt(match[2], 10) - 1;
      day = parseInt(match[3], 10);
      hour = parseInt(match[4], 10);
      minute = parseInt(match[5], 10);
    } else {
      const d = new Date(dateStr);
      if (isNaN(d.getTime())) return '';
      year = d.getFullYear();
      month = d.getMonth();
      day = d.getDate();
      hour = d.getHours();
      minute = d.getMinutes();
    }

    const now = new Date();
    const isToday = now.getFullYear() === year && now.getMonth() === month && now.getDate() === day;

    const tomorrow = new Date(now);
    tomorrow.setDate(tomorrow.getDate() + 1);
    const isTomorrow = tomorrow.getFullYear() === year && tomorrow.getMonth() === month && tomorrow.getDate() === day;

    const timeStr = `${String(hour).padStart(2, '0')}:${String(minute).padStart(2, '0')}`;

    if (isToday) {
      return `Bugun soat ${timeStr}`;
    }
    if (isTomorrow) {
      return `Ertaga soat ${timeStr}`;
    }
    const d = new Date(year, month, day, hour, minute);
    const dateFormatted = d.toLocaleDateString('uz-UZ', { day: 'numeric', month: 'short' });
    return `${dateFormatted}, soat ${timeStr}`;
  } catch {
    return '';
  }
}

export default function MockLobbyPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { access, authReady, user } = useAuthStore();

  const [data, setData] = useState<MockLobbyData | null>(null);
  const [leaderboard, setLeaderboard] = useState<LeaderboardPayload | null>(null);
  const [regName, setRegName] = useState('');
  const [regPhone, setRegPhone] = useState('+998 ');
  const [regRegion, setRegRegion] = useState('Toshkent shahri');
  const [registering, setRegistering] = useState(false);
  const [loading, setLoading] = useState(true);
  const [reminded, setReminded] = useState(false);
  const [togglingReminder, setTogglingReminder] = useState(false);
  const [starting, setStarting] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState<number | null>(null);
  const [copied, setCopied] = useState(false);
  const [shareModalOpen, setShareModalOpen] = useState(false);
  const [readinessChecks, setReadinessChecks] = useState<Record<string, boolean>>({
    net: true,
    notes: false,
    focus: false,
  });

  function toggleCheck(key: string) {
    setReadinessChecks((prev) => ({ ...prev, [key]: !prev[key] }));
    soundFX.click();
  }

  // Load Lobby Data
  useEffect(() => {
    if (authReady && !access) {
      router.replace(`/register?next=${encodeURIComponent(`/tests/mock/${id}`)}`);
      return;
    }
    if (!access) return;
    apiFetch<MockLobbyData>(`/api/tests/${id}/lobby/`)
      .then((res) => {
        setData(res);
        setReminded(res.is_reminded);
        if (res.registration) {
          setRegName(res.registration.full_name || '');
          setRegPhone(res.registration.phone || '+998 ');
          if (res.registration.region) setRegRegion(res.registration.region);
        } else if (user) {
          const defaultName = [user.first_name, user.last_name].filter(Boolean).join(' ') || user.username || '';
          setRegName(defaultName);
          if ((user as { phone?: string }).phone) setRegPhone((user as { phone?: string }).phone!);
          if ((user as { region?: string }).region) setRegRegion((user as { region?: string }).region!);
        }
        apiFetch<LeaderboardPayload>(`/api/tests/${id}/leaderboard/`)
          .then((lb) => setLeaderboard(lb))
          .catch(() => {});

        if (res.scheduled_at) {
          const target = new Date(res.scheduled_at).getTime();
          const serverNow = new Date(res.server_now).getTime();
          const diff = Math.max(0, Math.floor((target - serverNow) / 1000));
          setSecondsLeft(diff);
        } else {
          setSecondsLeft(0);
        }
        setLoading(false);
      })
      .catch((e) => {
        toast.error(e instanceof Error ? e.message : 'Yuklashda xatolik yuz berdi');
        setLoading(false);
      });
  }, [id, access]);

  // Live countdown timer
  useEffect(() => {
    if (secondsLeft === null || secondsLeft <= 0) return;
    const interval = setInterval(() => {
      setSecondsLeft((prev) => {
        if (prev === null || prev <= 1) {
          clearInterval(interval);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(interval);
  }, [secondsLeft]);

  // Fanfare and soundFX when clock reaches 0
  const prevSecondsLeft = useRef<number | null>(null);
  useEffect(() => {
    if (prevSecondsLeft.current !== null && prevSecondsLeft.current > 0 && secondsLeft === 0) {
      soundFX.fanfare();
      celebrate();
      toast.success("🚀 Jonli mock imtihon boshlandi! Imtihonga kirishingiz mumkin.", { duration: 6000 });
    }
    prevSecondsLeft.current = secondsLeft;
  }, [secondsLeft]);

  // Reminder toggle
  async function toggleReminder() {
    setTogglingReminder(true);
    try {
      const res = await apiFetch<{ reminded: boolean; message: string }>(`/api/tests/${id}/remind/`, {
        method: 'POST',
      });
      setReminded(res.reminded);
      if (res.reminded) {
        toast.success("Eslatma yoqildi! Imtihon boshlanganda Telegramingizga xabar yuboriladi.");
      } else {
        toast.info("Eslatma bekor qilindi.");
      }
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Xatolik yuz berdi');
    } finally {
      setTogglingReminder(false);
    }
  }

  function handleShareToTelegram() {
    if (!data) return;
    soundFX.click();
    const origin = typeof window !== 'undefined' ? window.location.origin : 'https://ilmildizi.uz';
    const tgBotUrl = `https://t.me/ilmildiziuz_bot?start=mock_${data.id}`;
    const webUrl = `${origin}/tests/mock/${data.id}`;
    const shareText = `🔥 ${data.title} katta jonli mock imtihoniga taklif qilamiz!\n` +
      (data.subject ? `📌 Fan: ${data.subject}\n` : '') +
      (data.duration_minutes ? `⏳ Berilgan vaqt: ${data.duration_minutes} daqiqa\n` : '') +
      (data.questions_count ? `📝 Savollar: ${data.questions_count} ta\n` : '') +
      `🎯 Format: Milliy Sertifikat (A+ dan C+ gacha)\n\n` +
      `Barcha abituriyentlar bir vaqtda topshirmoqda. Siz ham bilimingizni sinab ko'ring!\n\n` +
      `📱 Telegram orqali topshirish:\n${tgBotUrl}\n\n` +
      `🌐 Sayt orqali topshirish:\n${webUrl}`;

    const tgShareUrl = `https://t.me/share/url?url=${encodeURIComponent(tgBotUrl)}&text=${encodeURIComponent(shareText)}`;

    if (typeof window !== 'undefined' && (window as unknown as { Telegram?: { WebApp?: { openTelegramLink: (url: string) => void } } })?.Telegram?.WebApp?.openTelegramLink) {
      (window as unknown as { Telegram: { WebApp: { openTelegramLink: (url: string) => void } } }).Telegram.WebApp.openTelegramLink(tgShareUrl);
    } else {
      window.open(tgShareUrl, '_blank');
    }
  }

  // Start test
  async function handleRegisterMock(e: React.FormEvent) {
    e.preventDefault();
    if (!regName.trim() || regName.trim().length < 2) {
      toast.error("Ism va familiyangizni to'liq kiriting.");
      return;
    }
    const digits = regPhone.replace(/\D/g, '');
    if (digits.length < 7) {
      toast.error("Telefon raqamingizni to'liq kiriting.");
      return;
    }
    setRegistering(true);
    try {
      const res = await apiFetch<{
        id: number;
        registration_id: string;
        status: string;
        full_name: string;
        phone: string;
        region: string;
        requires_payment: boolean;
        is_unlocked: boolean;
        price: number;
        plan_id: number | null;
        checkout_url: string | null;
      }>(`/api/tests/${id}/register/`, {
        method: 'POST',
        body: JSON.stringify({
          full_name: regName.trim(),
          phone: regPhone.trim(),
          region: regRegion.trim(),
        }),
      });
      setReminded(true);
      setData((prev) =>
        prev
          ? {
              ...prev,
              is_reminded: true,
              is_unlocked: res.is_unlocked,
              checkout_url: res.checkout_url,
              registration: {
                id: res.id,
                registration_id: res.registration_id,
                full_name: res.full_name,
                phone: res.phone,
                region: res.region,
                status: res.status,
                prize_status: 'NOT_ELIGIBLE',
                prize_title: '',
                prize_amount: 0,
                payment_id: null,
                payment_status: res.is_unlocked ? 'approved' : 'pending',
              },
            }
          : prev
      );
      if (res.requires_payment && res.checkout_url) {
        toast.success(`Ro'yxatdan o'tdingiz (#${res.registration_id})! Endi to'lovni tasdiqlang.`);
      } else {
        soundFX.fanfare();
        toast.success(`Tabriklaymiz! Ishtirokingiz tasdiqlandi (#${res.registration_id}).`);
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Ro'yxatdan o'tishda xatolik yuz berdi");
    } finally {
      setRegistering(false);
    }
  }

  async function startTest() {
    setStarting(true);
    try {
      const res = await apiFetch<{ attempt_id: number; mode?: string; completed?: boolean }>(
        `/api/tests/${id}/start/`,
        { method: 'POST' }
      );
      if (res.completed) {
        router.push(`/tests/${res.attempt_id}/feedback`);
        return;
      }
      router.push(res.mode === 'cefr' ? `/tests/${res.attempt_id}/exam` : `/tests/${res.attempt_id}`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Testni boshlab bo\'lmadi');
      setStarting(false);
    }
  }

  function copyShareLink() {
    const url = window.location.href;
    navigator.clipboard.writeText(url);
    setCopied(true);
    toast.success("Mock imtihon havolasi nusxalandi!");
    setTimeout(() => setCopied(false), 2500);
  }

  if (loading) {
    return (
      <div className="theme-pastel min-h-screen w-full">
        <AppShell />
        <div className="flex min-h-[60vh] items-center justify-center">
          <BrandLoader />
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="theme-pastel min-h-screen w-full">
        <AppShell />
        <div className="ps-scope mx-auto max-w-xl py-20 text-center">
          <AlertCircle className="mx-auto size-12 text-rose-500" />
          <h2 className="mt-4 text-xl font-bold">Mock imtihon topilmadi</h2>
          <p className="mt-2 text-sm text-muted-foreground">Bu imtihon hali nashr etilmagan yoki muddati o&apos;tgan bo&apos;lishi mumkin.</p>
          <Button asChild className="mt-6">
            <Link href="/tests">Testlar ro&apos;yxatiga qaytish</Link>
          </Button>
        </div>
      </div>
    );
  }

  // Calculate formatted countdown units
  const days = secondsLeft ? Math.floor(secondsLeft / 86400) : 0;
  const hours = secondsLeft ? Math.floor((secondsLeft % 86400) / 3600) : 0;
  const minutes = secondsLeft ? Math.floor((secondsLeft % 3600) / 60) : 0;
  const seconds = secondsLeft ? secondsLeft % 60 : 0;

  const isLiveNow = secondsLeft === 0;
  const isCefr =
    data.category === 'cefr' ||
    data.subject_slug === 'cefr' ||
    data.subject_slug === 'ingliz-tili' ||
    Boolean(data.title?.toLowerCase().includes('cefr'));
  const gradingScale = isCefr ? CEFR_GRADING_SCALE : MILLIY_GRADING_SCALE;
  const scheduledClock = getScheduledClock(data.scheduled_at);

  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="ps-scope mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 pb-24 pt-4">
        {/* Navigation Breadcrumb */}
        <div className="mb-5 flex items-center justify-between">
          <Link href="/tests" className="ps-chip transition-transform hover:-translate-x-0.5">
            <ChevronLeft className="size-4" /> Barcha testlar
          </Link>

          <Button
            variant="outline"
            size="sm"
            onClick={copyShareLink}
            className="ps-chip !h-auto gap-1.5 !border-0 text-xs"
          >
            {copied ? <Check className="size-3.5 text-emerald-500" /> : <Share2 className="size-3.5" />}
            {copied ? 'Nusxalandi!' : 'Ulashish'}
          </Button>
        </div>

        {/* 2-Column Responsive Dashboard Layout */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 xl:gap-8 items-start">
          
          {/* =========================================================
              LEFT / MAIN COLUMN (Hero + Countdown + Rules)
              ========================================================= */}
          <div className="lg:col-span-7 xl:col-span-7 space-y-6">
            <Reveal>
              <div className="relative overflow-hidden ps-card !rounded-[32px] p-6 sm:p-9">
                {/* Decorative background ambient glows */}
                <div className="pointer-events-none absolute -right-20 -top-20 size-60 rounded-full bg-[var(--ps-orange)] opacity-30" />
                <div className="pointer-events-none absolute -left-16 -bottom-16 size-40 rounded-tr-full bg-[var(--ps-purple)] opacity-20" />

                <div className="relative z-10 space-y-6">
                  {/* Badges */}
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge className="bg-amber-500/15 text-amber-500 border border-amber-500/30 gap-1.5 px-3 py-1 font-bold text-xs">
                      <Flame className="size-3.5 text-amber-500 animate-pulse" /> Jonli Mock Imtihon
                    </Badge>
                    <Badge variant="outline" className="border-sky-500/30 bg-sky-500/10 text-sky-400 font-semibold text-xs">
                      {data.subject}
                    </Badge>
                    <Badge variant="outline" className={isCefr ? "border-violet-500/30 bg-violet-500/10 text-violet-400 font-semibold text-xs" : "border-emerald-500/30 bg-emerald-500/10 text-emerald-400 font-semibold text-xs"}>
                      {isCefr ? 'CEFR / Multi-Level' : 'Milliy Sertifikat'}
                    </Badge>
                  </div>

                  {/* Title & Description */}
                  <div className="space-y-2">
                    <h1 className="text-2xl sm:text-3xl xl:text-4xl font-bold tracking-tight text-foreground leading-tight">
                      {data.title}
                    </h1>
                    <p className="text-xs sm:text-sm text-muted-foreground leading-relaxed pt-1">
                      {data.description || (isCefr ? "Rasmiy CEFR (BMB Multi-Level) formati bo'yicha katta sinov imtihoni. Barcha o'quvchilar bir vaqtda topshiradi." : "Rasmiy Milliy Sertifikat formati bo'yicha katta sinov imtihoni. Barcha o'quvchilar bir vaqtda topshiradi.")}
                    </p>
                  </div>

                  {/* 3 Quick Stat Cards */}
                  <div className="grid grid-cols-3 gap-2.5 sm:gap-3">
                    <div className="rounded-2xl border border-[var(--border-card)] bg-[var(--surface-hover)]/40 p-3 sm:p-3.5 text-center">
                      <span className="text-[12px] sm:text-xs font-semibold text-muted-foreground uppercase tracking-wider block">Savollar</span>
                      <span className="text-sm sm:text-lg font-bold text-foreground mt-0.5 block">{data.questions_count || (isCefr ? 73 : 45)} ta</span>
                    </div>
                    <div className="rounded-2xl border border-[var(--border-card)] bg-[var(--surface-hover)]/40 p-3 sm:p-3.5 text-center">
                      <span className="text-[12px] sm:text-xs font-semibold text-muted-foreground uppercase tracking-wider block">Vaqt</span>
                      <span className="text-sm sm:text-lg font-bold text-foreground mt-0.5 block">{data.duration_minutes || (isCefr ? 150 : 90)} daqiqa</span>
                    </div>
                    <div className="rounded-2xl border border-[var(--border-card)] bg-[var(--surface-hover)]/40 p-3 sm:p-3.5 text-center">
                      <span className="text-[12px] sm:text-xs font-semibold text-muted-foreground uppercase tracking-wider block">Baholash</span>
                      <span className={`text-sm sm:text-lg font-bold mt-0.5 block ${isCefr ? 'text-violet-500 dark:text-violet-400' : 'text-emerald-500 dark:text-emerald-400'}`}>
                        {isCefr ? 'C1 dan A2' : 'A+ dan C+'}
                      </span>
                    </div>
                  </div>

                  {/* Live Waiting Room Participants Social Proof */}
                  <div className="flex items-center justify-between p-3 sm:p-4 rounded-full bg-[var(--ps-green)]/15">
                    <div className="flex items-center gap-2.5">
                      <span className="relative flex size-3">
                        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-white opacity-75" />
                        <span className="relative inline-flex size-3 rounded-full bg-[var(--ps-orange)]" />
                      </span>
                      <span className="text-xs sm:text-sm font-bold text-foreground">
                        <strong className="text-emerald-400 font-mono text-sm sm:text-base mr-1">
                          {data.waiting_participants_count ?? 0}
                        </strong>
                        abituriyent ayni daqiqalarda kutish zalida
                      </span>
                    </div>
                    <div className="hidden sm:flex -space-x-1.5 overflow-hidden">
                      {['🧑‍🎓', '👩‍🎓', '👨‍💻', '👩‍🔬'].map((emoji, i) => (
                        <span key={i} className="inline-flex size-7 items-center justify-center rounded-full bg-[var(--surface-hover)] border border-[var(--border-card)] text-xs shadow-sm">
                          {emoji}
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* Status & Actions Section */}
                  {data.prize_description && (
                    <div className="flex items-center gap-3 rounded-2xl border border-amber-500/30 bg-amber-500/10 p-3.5 text-xs sm:text-sm">
                      <Award className="size-5 shrink-0 text-amber-500" />
                      <div>
                        <span className="font-bold text-amber-600 dark:text-amber-400">Sovrin jamg&apos;armasi: </span>
                        <span className="font-semibold text-foreground">{data.prize_description}</span>
                      </div>
                    </div>
                  )}

                  {data.sponsor_name && (
                    <p className="text-xs text-muted-foreground">
                      Homiy: <span className="font-semibold text-foreground">{data.sponsor_name}</span> (homiylik tadbiri)
                    </p>
                  )}

                  {/* Official Registration Ticket / Registration Form */}
                  {!data.has_completed && (
                    <div className="rounded-2xl border border-[var(--border-strong)] bg-[var(--surface-card)]/95 p-4 sm:p-5 space-y-4">
                      {data.registration ? (
                        <div className="space-y-3">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div>
                              <span className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground block">
                                Rasmiy ishtirokchi bileti
                              </span>
                              <div className="flex items-center gap-2 mt-0.5">
                                <span className="font-mono text-base sm:text-lg font-extrabold text-foreground">
                                  #{data.registration.registration_id}
                                </span>
                                <span className="text-xs text-muted-foreground">
                                  • {data.registration.full_name} {data.registration.region ? `(${data.registration.region})` : ''}
                                </span>
                              </div>
                            </div>
                            {data.registration.status === 'CONFIRMED' || data.is_unlocked ? (
                              <Badge className="bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30 font-bold">
                                ✅ Tasdiqlangan
                              </Badge>
                            ) : data.registration.status === 'DISQUALIFIED' ? (
                              <Badge className="bg-rose-500/15 text-rose-600 dark:text-rose-400 border border-rose-500/30 font-bold">
                                ⛔ Chetlatilgan
                              </Badge>
                            ) : (
                              <Badge className="bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/30 font-bold">
                                ⏳ To&apos;lov kutilmoqda
                              </Badge>
                            )}
                          </div>

                          {!data.is_unlocked && data.checkout_url && (
                            <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                              <div className="text-xs">
                                <p className="font-bold text-foreground">
                                  Qatnashish badali: {Number(data.price || 0).toLocaleString('uz-UZ')} so&apos;m
                                </p>
                                <p className="text-muted-foreground">
                                  {data.registration.payment_status === 'pending'
                                    ? "To'lov cheki yuborilgan — admin tasdiqlashini kuting."
                                    : "Imtihonga kirish ruxsatini olish uchun to'lovni tasdiqlang."}
                                </p>
                              </div>
                              <Button asChild size="sm" className="rounded-xl font-bold bg-amber-500 hover:bg-amber-600 text-black shrink-0">
                                <Link href={data.checkout_url}>
                                  {data.registration.payment_status === 'pending' ? "To'lov holati" : "To'lov qilish"} <ArrowRight className="size-4 ml-1" />
                                </Link>
                              </Button>
                            </div>
                          )}
                        </div>
                      ) : (
                        <form onSubmit={handleRegisterMock} className="space-y-3">
                          <div className="flex items-center justify-between">
                            <div>
                              <h3 className="text-sm sm:text-base font-bold text-foreground">
                                Respublika Mock imtihoniga ro&apos;yxatdan o&apos;tish
                              </h3>
                              <p className="text-xs text-muted-foreground">
                                Rasmiy reyting va sertifikatda ism-sharifingiz to&apos;g&apos;ri chiqishi uchun ma&apos;lumotlarni tasdiqlang.
                              </p>
                            </div>
                            <Badge variant="outline" className="font-bold text-xs shrink-0">
                              {data.is_premium && Number(data.price || 0) > 0
                                ? `${Number(data.price).toLocaleString('uz-UZ')} so'm`
                                : 'Bepul'}
                            </Badge>
                          </div>
                          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                            <input
                              type="text"
                              required
                              placeholder="Ism va familiyangiz"
                              value={regName}
                              onChange={(e) => setRegName(e.target.value)}
                              className="w-full rounded-xl border border-[var(--border-card)] bg-[var(--surface-hover)]/50 px-3 py-2 text-xs sm:text-sm font-medium text-foreground focus:outline-none focus:ring-2 focus:ring-emerald-500/40"
                            />
                            <input
                              type="tel"
                              required
                              placeholder="+998 90 123 45 67"
                              value={regPhone}
                              onChange={(e) => setRegPhone(e.target.value)}
                              className="w-full rounded-xl border border-[var(--border-card)] bg-[var(--surface-hover)]/50 px-3 py-2 text-xs sm:text-sm font-medium text-foreground focus:outline-none focus:ring-2 focus:ring-emerald-500/40"
                            />
                            <select
                              value={regRegion}
                              onChange={(e) => setRegRegion(e.target.value)}
                              className="w-full rounded-xl border border-[var(--border-card)] bg-[var(--surface-hover)]/50 px-3 py-2 text-xs sm:text-sm font-medium text-foreground focus:outline-none focus:ring-2 focus:ring-emerald-500/40"
                            >
                              {[
                                'Toshkent shahri',
                                'Toshkent viloyati',
                                'Samarqand',
                                "Farg'ona",
                                'Andijon',
                                'Namangan',
                                'Buxoro',
                                'Navoiy',
                                'Qashqadaryo',
                                'Surxondaryo',
                                'Jizzax',
                                'Sirdaryo',
                                'Xorazm',
                                "Qoraqalpog'iston",
                              ].map((r) => (
                                <option key={r} value={r}>
                                  {r}
                                </option>
                              ))}
                            </select>
                          </div>
                          <Button
                            type="submit"
                            disabled={registering}
                            className="w-full rounded-xl font-bold bg-emerald-600 hover:bg-emerald-700 text-white"
                          >
                            {registering
                              ? "Ro'yxatdan o'tkazilmoqda..."
                              : data.can_use_mock_credit
                                ? "Ro'yxatdan o'tish (1 ta PRO MAX krediti sarflanadi)"
                              : data.is_premium && !data.is_unlocked && Number(data.price || 0) > 0
                                ? `Ro'yxatdan o'tish va to'lovga o'tish (${Number(data.price).toLocaleString('uz-UZ')} so'm)`
                                : "Rasmiy ro'yxatdan o'tish (Bepul)"}
                          </Button>
                        </form>
                      )}
                    </div>
                  )}

                  {data.has_completed ? (
                    <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-4 sm:p-5 space-y-3">
                      <div className="flex items-center gap-3">
                        <CheckCircle2 className="size-6 text-emerald-500 shrink-0" />
                        <div>
                          <h4 className="font-bold text-foreground text-sm sm:text-base">Siz ushbu mock imtihonni topshirgansiz</h4>
                          <p className="text-xs text-muted-foreground">Natijangiz: <strong className="text-emerald-400 font-mono text-sm">{data.completed_score?.toFixed(0)}%</strong></p>
                        </div>
                      </div>
                      <Button asChild className="w-full rounded-xl font-bold bg-emerald-600 hover:bg-emerald-700 text-white">
                        <Link href={`/tests/${data.completed_attempt_id}/feedback`}>
                          Natijalar va Tahlilni ko&apos;rish <ArrowRight className="size-4 ml-1.5" />
                        </Link>
                      </Button>
                    </div>
                  ) : isLiveNow || data.has_active_attempt ? (
                    data.is_premium && !data.is_unlocked && !data.has_active_attempt ? (
                      <div className="rounded-[26px] border border-amber-500/40 bg-amber-500/10 p-5 sm:p-6 space-y-4">
                        <div className="flex items-center justify-between">
                          <span className="text-xs sm:text-sm font-bold uppercase tracking-wider text-amber-600 dark:text-amber-400">
                            Imtihon boshlangan — Kirish uchun to&apos;lov talab qilinadi
                          </span>
                          <Badge className="rounded-full bg-amber-500 text-black font-bold text-xs">
                            {Number(data.price || 0).toLocaleString('uz-UZ')} so&apos;m
                          </Badge>
                        </div>
                        {data.checkout_url && (
                          <Button asChild size="lg" className="w-full rounded-full font-bold text-base bg-amber-500 hover:bg-amber-600 text-black h-12">
                            <Link href={data.checkout_url}>
                              To&apos;lovni amalga oshirish va kirish <ArrowRight className="size-5 ml-2" />
                            </Link>
                          </Button>
                        )}
                      </div>
                    ) : (
                    <div className="rounded-[26px] bg-[var(--ps-green)] text-white p-5 sm:p-6 space-y-4">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="relative flex size-3">
                            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-white opacity-75" />
                            <span className="relative inline-flex size-3 rounded-full bg-[var(--ps-orange)]" />
                          </span>
                          <span className="text-xs sm:text-sm font-bold uppercase tracking-wider text-white">
                            {data.has_active_attempt ? "Imtihoningiz davom etmoqda" : "Imtihon ochiq — Hoziroq boshlang!"}
                          </span>
                        </div>
                        <Badge className="rounded-full bg-[#080808] text-[var(--ps-orange)] font-bold text-xs">JONLI EFIR</Badge>
                      </div>

                      <Button
                        size="lg"
                        onClick={startTest}
                        disabled={starting}
                        className="w-full rounded-full font-bold text-base sm:text-lg bg-[#080808] hover:bg-black text-[#FFFCF7] h-14 dark:bg-[#FFFCF7] dark:text-[#080808]"
                      >
                        {starting ? 'Boshlanmoqda...' : data.has_active_attempt ? 'Davom ettirish 🚀' : 'Imtihonni boshlash 🚀'}
                        <ArrowRight className="size-5 ml-2" />
                      </Button>
                    </div>
                    )
                  ) : (
                    <div className="space-y-5 rounded-2xl border border-[var(--border-strong)] bg-[var(--surface-card)]/90 p-5 sm:p-6 backdrop-blur-md">
                      <div className="flex items-center justify-between">
                        <span className="text-[12px] font-bold uppercase tracking-widest text-muted-foreground flex items-center gap-1.5">
                          <Clock className="size-3.5 text-amber-500" /> Boshlanishiga qoldi:
                        </span>
                        <span className="text-[12px] text-muted-foreground font-medium">
                          {data.scheduled_at ? formatScheduledTime(data.scheduled_at) : 'Tez kunda'}
                        </span>
                      </div>

                      {/* High-Tech Countdown Display */}
                      <div className="grid grid-cols-4 gap-2 sm:gap-3">
                        {[
                          { label: 'Kun', val: days },
                          { label: 'Soat', val: hours },
                          { label: 'Daqiqa', val: minutes },
                          { label: 'Soniya', val: seconds },
                        ].map((item, idx) => (
                          <div key={idx} className="flex flex-col items-center justify-center rounded-2xl border border-[var(--border-card)] bg-[var(--surface-hover)]/70 p-3 sm:p-4 shadow-sm">
                            <span className="text-2xl sm:text-4xl font-bold tabular-nums font-mono text-foreground tracking-tight">
                              {String(item.val).padStart(2, '0')}
                            </span>
                            <span className="text-[12px] sm:text-xs font-semibold text-muted-foreground uppercase mt-1">
                              {item.label}
                            </span>
                          </div>
                        ))}
                      </div>

                      {/* Interactive Readiness Checklist */}
                      <div className="p-4 rounded-2xl border border-[var(--border-card)] bg-[var(--surface-hover)]/30 space-y-2.5">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold uppercase tracking-wider text-muted-foreground flex items-center gap-1.5">
                            <ShieldCheck className="size-4 text-emerald-500" /> Tayyorgarlik cheklisti:
                          </span>
                          <span className="text-[12px] font-mono font-bold text-emerald-400">
                            {Object.values(readinessChecks).filter(Boolean).length}/3 tayyor
                          </span>
                        </div>
                        <div className="space-y-1.5">
                          {[
                            { key: 'net', text: 'Barqaror internet aloqasi tekshirildi' },
                            { key: 'notes', text: "Qoralama qog'oz va ruchka tayyorlab qo'yildi" },
                            { key: 'focus', text: "Chalg'ituvchi ilovalar va xabarlar o'chirildi" },
                          ].map((item) => (
                            <button
                              key={item.key}
                              type="button"
                              onClick={() => toggleCheck(item.key)}
                              className={cn(
                                "w-full flex items-center gap-2.5 p-2 rounded-xl border text-left transition-all text-xs font-medium",
                                readinessChecks[item.key]
                                  ? "bg-emerald-500/10 border-emerald-500/30 text-foreground"
                                  : "bg-[var(--surface-card)]/50 border-[var(--border-card)] text-muted-foreground hover:bg-[var(--surface-hover)]"
                              )}
                            >
                              <div className={cn(
                                "size-4 rounded-md flex items-center justify-center border transition-all shrink-0",
                                readinessChecks[item.key] ? "bg-emerald-500 border-emerald-500 text-white" : "border-muted-foreground/40"
                              )}>
                                {readinessChecks[item.key] && <Check className="size-3 stroke-[3]" />}
                              </div>
                              <span>{item.text}</span>
                            </button>
                          ))}
                        </div>
                      </div>

                      {/* Reminder & Share Actions */}
                      <div className="space-y-2 pt-1">
                        <Button
                          variant={reminded ? 'outline' : 'default'}
                          size="lg"
                          onClick={toggleReminder}
                          disabled={togglingReminder}
                          className={cn(
                            "w-full rounded-2xl font-bold text-xs sm:text-sm shadow-md min-h-12 h-auto py-3 px-4 whitespace-normal text-center leading-snug transition-all",
                            reminded
                              ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500/20 hover:text-emerald-300"
                              : "bg-primary text-primary-foreground hover:bg-primary/90"
                          )}
                        >
                          {reminded ? (
                            <span className="flex items-center justify-center gap-2">
                              <CheckCircle2 className="size-4 sm:size-5 text-emerald-400 shrink-0" />
                              <span>Telegram eslatma yoqilgan {scheduledClock ? `(${scheduledClock} da xabar boradi)` : ''}</span>
                            </span>
                          ) : (
                            <span className="flex items-center justify-center gap-2">
                              <Bell className="size-4 sm:size-5 animate-wiggle shrink-0 text-amber-400" />
                              <span>Menga Telegramdan eslatish</span>
                            </span>
                          )}
                        </Button>

                        <div className="flex items-center gap-2">
                          <Button
                            type="button"
                            variant="outline"
                            onClick={handleShareToTelegram}
                            className="flex-1 rounded-2xl border-[var(--border-strong)] bg-[var(--surface-card)] hover:bg-[var(--surface-hover)] text-xs font-semibold py-2.5 h-auto text-foreground flex items-center justify-center gap-2 shadow-sm transition-all"
                          >
                            <Send className="size-3.5 text-sky-400" />
                            <span>Do&apos;stlarni Telegram orqali taklif qilish</span>
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="icon"
                            onClick={() => {
                              soundFX.click();
                              setShareModalOpen(true);
                            }}
                            title="Ulashish parametrlari va havolalarni nusxalash"
                            className="size-10 rounded-2xl shrink-0 border-[var(--border-strong)] bg-[var(--surface-card)] hover:bg-[var(--surface-hover)] text-muted-foreground hover:text-foreground shadow-sm"
                          >
                            <Share2 className="size-4 text-sky-400" />
                          </Button>
                        </div>
                      </div>
                    </div>
                  )}

                </div>
              </div>
            </Reveal>

            {/* Imtihon Qoidalari va Yo'riqnoma */}
            <Reveal delay={0.1}>
              <Card className="border-[var(--border-card)] bg-[var(--surface-card-soft)]/90 shadow-sm">
                <CardHeader className="pb-3 pt-5 px-5">
                  <CardTitle className="text-sm sm:text-base font-bold flex items-center gap-2 text-foreground">
                    <FileText className="size-4 text-sky-500" /> Imtihon Qoidalari va Muhim Eslatmalar
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-2.5 px-5 pb-5 text-xs sm:text-sm text-muted-foreground leading-relaxed">
                  <div className="flex items-start gap-3 rounded-xl border border-[var(--border-card)] bg-[var(--surface-hover)]/30 p-3">
                    <Clock className="size-4 text-amber-500 shrink-0 mt-0.5" />
                    <div>
                      <b className="text-foreground font-semibold">Bir martalik kirish:</b> Imtihon boshlangandan keyin taymer orqaga sanaydi. Sahifani yangilasangiz ham, berilgan {data.duration_minutes} daqiqalik vaqt to&apos;xtamaydi.
                    </div>
                  </div>

                  <div className="flex items-start gap-3 rounded-xl border border-[var(--border-card)] bg-[var(--surface-hover)]/30 p-3">
                    <CheckCircle2 className="size-4 text-emerald-500 shrink-0 mt-0.5" />
                    <div>
                      <b className="text-foreground font-semibold">Avtomatik saqlash:</b> Har bir savolga belgilangan javob avtomatik tarzda tizimga saqlanib boradi.
                    </div>
                  </div>

                  <div className="flex items-start gap-3 rounded-xl border border-[var(--border-card)] bg-[var(--surface-hover)]/30 p-3">
                    <Award className="size-4 text-purple-500 shrink-0 mt-0.5" />
                    <div>
                      <b className="text-foreground font-semibold">Natijalar va Sertifikat:</b> Imtihonni topshirganingizdan so&apos;ng darhol natijangiz, to&apos;plagan ballingiz, xatolar tahlili va sertifikat taqdim etiladi.
                    </div>
                  </div>
                </CardContent>
              </Card>
            </Reveal>

            {/* Rasmiy Respublika Mock Reytingi (Leaderboard) */}
            {leaderboard && leaderboard.results.length > 0 && (
              <Reveal delay={0.12}>
                <Card className="border-[var(--border-card)] bg-[var(--surface-card-soft)]/90 shadow-sm overflow-hidden">
                  <CardHeader className="pb-3 pt-5 px-5 flex flex-row items-center justify-between">
                    <CardTitle className="text-sm sm:text-base font-bold flex items-center gap-2 text-foreground">
                      <Users className="size-4 text-emerald-500" /> Rasmiy Reyting Jadvali ({leaderboard.total_completed} ishtirokchi)
                    </CardTitle>
                    {leaderboard.my_rank && (
                      <Badge className="bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30 font-bold text-xs">
                        Sizning o&apos;rningiz: #{leaderboard.my_rank}
                      </Badge>
                    )}
                  </CardHeader>
                  <CardContent className="p-0">
                    <div className="divide-y divide-[var(--border-card)] max-h-[380px] overflow-y-auto">
                      {leaderboard.results.slice(0, 30).map((row) => (
                        <div
                          key={row.attempt_id}
                          className={cn(
                            'flex items-center justify-between px-5 py-3 text-xs sm:text-sm',
                            row.is_me && 'bg-emerald-500/10 font-bold'
                          )}
                        >
                          <div className="flex items-center gap-3 min-w-0">
                            <span className="font-mono font-bold w-7 text-center shrink-0">
                              {row.is_disqualified ? '⛔' : row.rank === 1 ? '🥇' : row.rank === 2 ? '🥈' : row.rank === 3 ? '🥉' : `#${row.rank}`}
                            </span>
                            <div className="min-w-0">
                              <p className="truncate font-semibold text-foreground">
                                {row.student_name} {row.is_me && '(Siz)'}
                              </p>
                              <p className="truncate text-[11px] text-muted-foreground">
                                {[row.region, row.registration_id ? `#${row.registration_id}` : null, row.duration_str]
                                  .filter(Boolean)
                                  .join(' • ')}
                              </p>
                            </div>
                          </div>
                          <div className="text-right shrink-0 ml-3">
                            <span className="font-mono font-bold text-foreground block">
                              {row.score.toFixed(1)}%
                            </span>
                            <span className="text-[11px] text-muted-foreground">
                              {row.correct_answers}/{row.total_questions} to&apos;g&apos;ri
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              </Reveal>
            )}
          </div>

          {/* =========================================================
              RIGHT / SIDEBAR COLUMN (Grading Scale & Telegram Info)
              ========================================================= */}
          <div className="lg:col-span-5 xl:col-span-5 space-y-6 lg:sticky lg:top-20">
            
            {/* Baholash Mezonlari Card */}
            <Reveal delay={0.15}>
              <Card className="border-[var(--border-card)] bg-[var(--surface-card-medium)] shadow-xl overflow-hidden">
                <CardHeader className="border-b border-[var(--border-card)] bg-[var(--surface-hover)]/60 p-4">
                  <div className="flex items-center gap-3">
                    <div className={`flex size-9 items-center justify-center rounded-xl shrink-0 ${isCefr ? 'bg-violet-500/15 text-violet-500' : 'bg-emerald-500/15 text-emerald-500'}`}>
                      <ShieldCheck className="size-5" />
                    </div>
                    <div>
                      <CardTitle className="text-sm sm:text-base font-bold text-foreground">Baholash Mezonlari</CardTitle>
                      <p className="text-[12px] text-muted-foreground">
                        {isCefr ? "CEFR B2-C1 ballari bo'yicha darajalar taqsimoti" : "To'plangan ballar bo'yicha darajalar taqsimoti"}
                      </p>
                    </div>
                  </div>
                </CardHeader>

                <CardContent className="p-0">
                  {/* Table Header Row */}
                  <div className="grid grid-cols-12 items-center bg-[var(--surface-hover)]/80 px-4 py-2.5 text-[12px] font-bold uppercase tracking-wider text-muted-foreground border-b border-[var(--border-card)]">
                    <div className="col-span-5">{isCefr ? "To'plangan ball" : "Ball oralig'i"}</div>
                    <div className="col-span-4">Daraja</div>
                    <div className="col-span-3 text-right">Sertifikat</div>
                  </div>

                  {/* Table Rows */}
                  <div className="divide-y divide-[var(--border-card)]">
                    {gradingScale.map((item, idx) => (
                      <div
                        key={idx}
                        className="grid grid-cols-12 items-center px-4 py-2.5 transition-colors hover:bg-[var(--surface-hover)]/30 text-xs"
                      >
                        {/* Range Column */}
                        <div className="col-span-5 pr-2">
                          <div className="font-mono font-bold text-foreground text-xs leading-snug">
                            {item.score}
                          </div>
                          {item.percent && (
                            <div className="text-[12px] font-mono text-muted-foreground leading-tight mt-0.5">
                              {item.percent}
                            </div>
                          )}
                        </div>

                        {/* Label Column */}
                        <div className="col-span-4 text-left text-muted-foreground font-medium text-xs leading-tight pr-1">
                          {item.label}
                        </div>

                        {/* Badge Column (Aligned right) */}
                        <div className="col-span-3 text-right">
                          <span className={`inline-flex items-center justify-center min-w-[38px] px-2 py-1 rounded-md text-xs font-bold border ${item.tone}`}>
                            {item.grade}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>

                  {!isCefr && (
                    <div className="border-t border-[var(--border-card)] bg-[var(--surface-hover)]/40 p-3.5 space-y-1.5">
                      <div className="flex items-center gap-1.5 text-xs font-bold text-foreground">
                        <Sparkles className="size-3.5 text-emerald-400" />
                        <span>Rasch Modeli (BMB / DTM Standarti)</span>
                      </div>
                      <p className="text-[12px] text-muted-foreground leading-relaxed">
                        Ushbu imtihon Bilim va malakalarni baholash agentligi (BMB) ning rasmiy Rasch (Item Response Theory) modeli: <code className="text-emerald-400 font-mono">P = e^(θ - b) / (1 + e^(θ - b))</code> bo&apos;yicha hisoblanadi. Savollar qiyinligi <code className="text-emerald-400 font-mono">b = ln((N - R)/R)</code> bo&apos;yicha aniqlanib, natija 70 ballik shkalaga o&apos;tkaziladi.
                      </p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </Reveal>

            {/* Telegram Info Card */}
            <Reveal delay={0.2}>
              <div className="rounded-[26px] bg-[var(--ps-blue)] text-[#080808] p-5 space-y-2.5">
                <div className="flex items-center gap-2 text-sky-400 font-bold text-xs sm:text-sm">
                  <Send className="size-4" /> Telegram Bot xabarnomasi
                </div>
                <p className="text-xs text-muted-foreground leading-relaxed">
                  Eslatmani yoqqan bo&apos;lsangiz, {scheduledClock ? <>soat <b>{scheduledClock}</b> da</> : 'imtihon boshlanishi bilan'} Telegram botimiz sizga to&apos;g&apos;ridan-to&apos;g&apos;ri imtihon boshlanganligi haqida xabar va bevosita testga o&apos;tish tugmasini yuboradi.
                </p>
              </div>
            </Reveal>

          </div>

        </div>
      </main>
      {data && (
        <ShareTestModal
          test={{
            id: data.id,
            title: data.title,
            subject: data.subject,
            duration_minutes: data.duration_minutes,
          }}
          isOpen={shareModalOpen}
          onClose={() => setShareModalOpen(false)}
        />
      )}
    </div>
  );
}
