'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { History, ChevronLeft, ChevronRight, ArrowRight, ArrowUpRight } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import { useAuthStore } from '@/lib/auth-store';
import AppShell from '@/components/AppShell';
import { Skeleton } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';

import ShareToCommunityModal from '@/components/student/ShareToCommunityModal';

type HistoryEntry = {
  id: number; test_title: string; score: number | null;
  correct_answers: number; wrong_answers: number; skipped_answers: number; completed_at: string;
};

type HistoryResponse = {
  results: HistoryEntry[]; page: number; num_pages: number; has_next: boolean; has_prev: boolean;
};

export default function HistoryPage() {
  const { access, user } = useAuthStore();
  const [data, setData] = useState<HistoryResponse | null>(null);
  const [page, setPage] = useState(1);
  const [sharingAttempt, setSharingAttempt] = useState<HistoryEntry | null>(null);

  useEffect(() => {
    if (!access) return;
    apiFetch<HistoryResponse>(`/api/tests/history/?page=${page}`).then(setData)
      .catch((e) => toast.error(e instanceof Error ? e.message : "Yuklashda xatolik yuz berdi"));
  }, [access, page]);

  const scores = (data?.results || []).flatMap((e) => (e.score === null ? [] : [e.score]));
  const avg = scores.length ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length) : null;
  const best = scores.length ? Math.round(Math.max(...scores)) : null;

  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="page-shell flex-1 space-y-4 p-4 pb-28 sm:p-6">
        <Link href="/tests" aria-label="Testlarga qaytish" className="flex size-12 items-center justify-center rounded-full bg-[var(--surface-card)]">
          <ChevronLeft className="size-5" />
        </Link>
        <div>
          <h1 className="text-[32px] font-bold">Testlar tarixi</h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">Barcha topshirilgan imtihonlar, natijalar va ulashish.</p>
        </div>

        <div className={cn('grid items-start gap-4 xl:gap-6', !!data?.results.length && 'xl:grid-cols-2')}>
        {data && data.results.length > 0 && (
          <div className="grid grid-cols-3 gap-2.5">
            {[
              { value: data.results.length, label: data.num_pages > 1 ? 'shu sahifada' : 'test', tone: 'bg-lilac' },
              { value: avg == null ? '—' : `${avg}%`, label: "o'rtacha", tone: 'bg-butter' },
              { value: best == null ? '—' : `${best}%`, label: 'eng yaxshi', tone: 'bg-mint' },
            ].map((k) => (
              <div key={k.label} className={cn('rounded-3xl px-2 py-4 text-center', k.tone)}>
                <p className="ps-num text-[28px] leading-none">{k.value}</p>
                <p className="mt-1.5 text-xs opacity-65">{k.label}</p>
              </div>
            ))}
          </div>
        )}
        <div className="min-w-0 space-y-3">
        {!data && (
          <div className="space-y-3">
            {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-[92px] w-full rounded-card bg-white/40" />)}
          </div>
        )}

        {data?.results.length === 0 && (
          <div className="ps-card flex flex-col items-center px-6 py-16 text-center">
            <span className="flex size-16 items-center justify-center rounded-full bg-[var(--ps-orange)] text-[var(--ps-ink-solid)]">
              <History className="size-7" />
            </span>
            <p className="ps-display mt-4 text-[26px]">Hali test yechilmagan</p>
            <Link href="/tests" className="ps-btn ps-btn-ink mt-5">
              Birinchi testni boshlash
              <span className="ps-btn-arrow"><ArrowRight className="size-4" /></span>
            </Link>
          </div>
        )}

        <div className="space-y-2.5">
          {data?.results.map((e) => {
            const score = e.score;
            const tone = score === null ? 'bg-soft' : score >= 80 ? 'bg-mint' : score >= 50 ? 'bg-butter' : 'bg-peach';
            const href = `/tests/${e.id}/feedback`;
            return (
              <div key={e.id} className="ps-card !rounded-[24px] p-3.5">
                <div className="flex items-center gap-3">
                  <Link href={href} className="flex min-w-0 flex-1 items-center gap-3">
                    <span className={cn('ps-num flex size-[52px] shrink-0 items-center justify-center rounded-2xl text-[15px]', tone)}>
                      {score !== null ? `${score.toFixed(0)}%` : '—'}
                    </span>
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-bold">{e.test_title}</span>
                      <span className="block text-xs text-[var(--text-muted)]">{new Date(e.completed_at).toLocaleString('uz-UZ')}</span>
                    </span>
                  </Link>
                  <Link href={href} aria-label="Natijani ko'rish" className="flex size-9 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground">
                    <ArrowUpRight className="size-4" />
                  </Link>
                </div>
                <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] font-semibold">
                  <span className="rounded-full bg-mint px-2.5 py-1">{e.correct_answers} to&apos;g&apos;ri</span>
                  <span className="rounded-full bg-peach px-2.5 py-1">{e.wrong_answers} xato</span>
                  <span className="rounded-full bg-soft px-2.5 py-1">{e.skipped_answers} javobsiz</span>
                  <button type="button" onClick={() => setSharingAttempt(e)} className="ml-auto cursor-pointer text-xs font-bold text-indigo-ink">
                    Ulashish
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        {data && data.num_pages > 1 && (
          <div className="flex items-center justify-between pt-2">
            <button type="button" disabled={!data.has_prev} onClick={() => setPage((p) => p - 1)} className="ps-btn ps-btn-ghost">
              <ChevronLeft className="size-4" /> Oldingi
            </button>
            <span className="ps-chip">Sahifa {data.page} / {data.num_pages}</span>
            <button type="button" disabled={!data.has_next} onClick={() => setPage((p) => p + 1)} className="ps-btn ps-btn-ink">
              Keyingi <ChevronRight className="size-4" />
            </button>
          </div>
        )}

        </div>
        </div>

        {sharingAttempt && (
          <ShareToCommunityModal
            open={Boolean(sharingAttempt)}
            onOpenChange={(open) => {
              if (!open) setSharingAttempt(null);
            }}
            attemptId={sharingAttempt.id}
            testTitle={sharingAttempt.test_title}
            score={((sharingAttempt.score || 0) / 100) * 70}
            percentage={sharingAttempt.score || 0}
            studentName={`${user?.first_name || user?.username || ''} ${user?.last_name || ''}`.trim()}
            date={sharingAttempt.completed_at}
            correctCount={sharingAttempt.correct_answers}
            totalQuestions={(sharingAttempt.correct_answers || 0) + (sharingAttempt.wrong_answers || 0) + (sharingAttempt.skipped_answers || 0)}
          />
        )}
      </main>
    </div>
  );
}
