'use client';

import { useCallback, useEffect, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Gauge, CheckCircle2, XCircle, ArrowRight, Loader2 } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import { useAuthStore } from '@/lib/auth-store';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { cn } from '@/lib/utils';

type Choice = { id: number; text: string };
type DiagnosticItem = { id: number; body: string; options: Choice[] };
type StartResponse = { question_ids: number[]; items: DiagnosticItem[] };
type ScoreResult = {
  theta: number;
  seeded_topics: number;
  mastery_map: Record<string, number>;
};

export default function DiagnosticPage() {
  const router = useRouter();
  const params = useSearchParams();
  const subjectId = params.get('subject_id');
  const { access } = useAuthStore();

  const [loading, setLoading] = useState(false);
  const [items, setItems] = useState<DiagnosticItem[]>([]);
  const [questionIds, setQuestionIds] = useState<number[]>([]);
  const [current, setCurrent] = useState(0);
  const [answers, setAnswers] = useState<{ question_id: number; choice_id: number; is_correct: boolean }[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [result, setResult] = useState<ScoreResult | null>(null);
  const [scoring, setScoring] = useState(false);

  const startDiagnostic = useCallback(async () => {
    if (!subjectId) return;
    setLoading(true);
    try {
      const data = await apiFetch<StartResponse>('/api/dashboard/diagnostic/start/', {
        method: 'POST',
        body: JSON.stringify({ subject_id: Number(subjectId) }),
      });
      setItems(data.items);
      setQuestionIds(data.question_ids);
      setCurrent(0);
      setAnswers([]);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Diagnostikani boshlashda xatolik");
    } finally {
      setLoading(false);
    }
  }, [subjectId]);

  useEffect(() => {
    if (access && subjectId) startDiagnostic();
  }, [access, subjectId, startDiagnostic]);

  const handleAnswer = useCallback((choiceId: number) => {
    setSelected(choiceId);
  }, []);

  const handleNext = useCallback(async () => {
    if (selected === null) return;
    const item = items[current];
    const isCorrect = item.options.findIndex((o) => o.id === selected) === 0;
    const newAnswers = [...answers, { question_id: item.id, choice_id: selected, is_correct: isCorrect }];
    setAnswers(newAnswers);
    setSelected(null);

    if (current + 1 < items.length) {
      setCurrent(current + 1);
    } else {
      setScoring(true);
      try {
        const scoreData = await apiFetch<ScoreResult>('/api/dashboard/diagnostic/score/', {
          method: 'POST',
          body: JSON.stringify({
            question_ids: questionIds,
            answers: newAnswers.map((a) => ({ question_id: a.question_id, is_correct: a.is_correct })),
          }),
        });
        setResult(scoreData);
      } catch (e) {
        toast.error(e instanceof Error ? e.message : "Natijalarni yuklashda xatolik");
      } finally {
        setScoring(false);
      }
    }
  }, [selected, items, current, answers, questionIds]);

  if (!subjectId) {
    return (
      <main className="page-shell flex-1 min-w-0 space-y-5 p-3.5 py-4 pb-32 sm:space-y-6 sm:p-6 sm:pb-28 md:pb-12 lg:p-8">
        <div className="flex min-h-[60vh] items-center justify-center">
          <Card className="max-w-sm">
            <CardContent className="py-8 text-center">
              <Gauge className="mx-auto mb-3 size-10 text-muted-foreground" />
              <p className="font-medium">Fan tanlanmagan</p>
              <p className="mt-1 text-sm text-muted-foreground">Diagnostika uchun fanni tanlang.</p>
              <Button className="mt-4" onClick={() => router.push('/dashboard')}>Bosh sahifa</Button>
            </CardContent>
          </Card>
        </div>
      </main>
    );
  }

  if (result) {
    const masteryEntries = Object.entries(result.mastery_map || {});
    return (
      <main className="page-shell flex-1 min-w-0 space-y-5 p-3.5 py-4 pb-32 sm:space-y-6 sm:p-6 sm:pb-28 md:pb-12 lg:p-8">
        <div className="mx-auto max-w-lg space-y-6 py-8">
          <div className="text-center">
            <div className="mx-auto mb-4 flex size-16 items-center justify-center rounded-full bg-[var(--success-soft)]">
              <CheckCircle2 className="size-8 text-[var(--success-text)]" />
            </div>
            <h1 className="text-2xl font-bold">Diagnostika tugadi!</h1>
            <p className="mt-1 text-muted-foreground">
              {result.seeded_topics} ta mavzu bo&apos;yicha boshlang&apos;ich daraja aniqlandi.
            </p>
          </div>

          {masteryEntries.length > 0 && (
            <Card>
              <CardContent className="py-4">
                <p className="mb-3 text-sm font-medium text-muted-foreground">Mavzular bo&apos;yicha daraja</p>
                <div className="space-y-2">
                  {masteryEntries.map(([topic, mastery]) => (
                    <div key={topic} className="flex items-center justify-between gap-3">
                      <span className="min-w-0 truncate text-sm">{topic}</span>
                      <div className="flex items-center gap-2">
                        <div className="h-2 w-20 overflow-hidden rounded-full bg-muted">
                          <div
                            className={cn(
                              'h-full rounded-full transition-all',
                              mastery > 0.7 ? 'bg-[var(--success-text)]' : mastery > 0.4 ? 'bg-[var(--warning-text)]' : 'bg-[var(--danger-text)]',
                            )}
                            style={{ width: `${Math.round(mastery * 100)}%` }}
                          />
                        </div>
                        <span className="w-10 text-right text-xs font-medium">{Math.round(mastery * 100)}%</span>
                      </div>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}

          <Button className="w-full" onClick={() => router.push('/dashboard')}>
            Bosh sahifaga qaytish
            <ArrowRight className="ml-2 size-4" />
          </Button>
        </div>
      </main>
    );
  }

  if (loading || scoring) {
    return (
      <main className="page-shell flex-1 min-w-0 space-y-5 p-3.5 py-4 pb-32 sm:space-y-6 sm:p-6 sm:pb-28 md:pb-12 lg:p-8">
        <div className="flex min-h-[60vh] items-center justify-center">
          <div className="text-center">
            <Loader2 className="mx-auto size-8 animate-spin text-muted-foreground" />
            <p className="mt-3 text-sm text-muted-foreground">
              {scoring ? "Natijalar hisoblanmoqda..." : "Diagnostika tayyorlanmoqda..."}
            </p>
          </div>
        </div>
      </main>
    );
  }

  if (items.length === 0) return null;

  const item = items[current];

  return (
    <main className="page-shell flex-1 min-w-0 space-y-5 p-3.5 py-4 pb-32 sm:space-y-6 sm:p-6 sm:pb-28 md:pb-12 lg:p-8">
      <div className="mx-auto max-w-2xl space-y-6 py-8">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Gauge className="size-5 text-[var(--tone-ai-text)]" />
            <span className="text-sm font-medium">Diagnostika</span>
          </div>
          <span className="text-sm text-muted-foreground">
            {current + 1} / {items.length}
          </span>
        </div>

        <div className="h-1.5 overflow-hidden rounded-full bg-muted">
          <div
            className="h-full rounded-full bg-[var(--tone-ai-text)] transition-all duration-300"
            style={{ width: `${((current + 1) / items.length) * 100}%` }}
          />
        </div>

        <Card>
          <CardContent className="py-6">
            <p className="text-lg font-medium leading-relaxed" dangerouslySetInnerHTML={{ __html: item.body }} />
          </CardContent>
        </Card>

        <div className="space-y-2.5">
          {item.options.map((option) => (
            <button
              key={option.id}
              type="button"
              onClick={() => handleAnswer(option.id)}
              className={cn(
                'flex w-full cursor-pointer items-center gap-3 rounded-xl border p-4 text-left transition-all',
                selected === option.id
                  ? 'border-[var(--tone-ai-text)] bg-[var(--tone-ai-soft)] shadow-sm'
                  : 'border-border hover:border-border/80 hover:bg-muted/50',
              )}
            >
              <div className={cn(
                'flex size-6 shrink-0 items-center justify-center rounded-full border text-xs font-medium',
                selected === option.id ? 'border-[var(--tone-ai-text)] bg-[var(--tone-ai-text)] text-white' : 'border-muted-foreground/30',
              )}>
                {selected === option.id && <CheckCircle2 className="size-4" />}
              </div>
              <span className="text-sm" dangerouslySetInnerHTML={{ __html: option.text }} />
            </button>
          ))}
        </div>

        <Button
          className="w-full"
          disabled={selected === null}
          onClick={handleNext}
        >
          {current + 1 < items.length ? 'Keyingi savol' : 'Yakunlash'}
          <ArrowRight className="ml-2 size-4" />
        </Button>
      </div>
    </main>
  );
}
