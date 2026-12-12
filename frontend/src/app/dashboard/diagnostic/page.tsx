'use client';

import { useCallback, useEffect, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Gauge, CheckCircle2, ArrowRight, Loader2 } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import { useAuthStore } from '@/lib/auth-store';
import { useApiQuery } from '@/lib/api-cache';
import KnowledgeMapCard, { type KnowledgeMap } from '@/components/dashboard/KnowledgeMapCard';
import ModernAppLayout from '@/components/layout/ModernAppLayout';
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

  const { data: knowledge } = useApiQuery<{ enabled: boolean } & Partial<KnowledgeMap>>(
    access && !subjectId ? '/api/dashboard/knowledge/' : null
  );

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
    const weak = knowledge?.items?.filter((t) => t.mastery < 50).length ?? 0;
    return (
      <ModernAppLayout>
        <div className="mx-auto max-w-2xl space-y-4 py-4">
          <section className="rounded-[32px] bg-lilac p-6">
            <p className="text-xs font-bold uppercase tracking-wider">Diagnostika</p>
            <h1 className="ps-display mt-1 text-[1.75rem]">
              {weak > 0 ? `${weak} ta mavzu takrorlashni kutyapti` : 'Bilim xaritasi'}
            </h1>
          </section>
          {knowledge?.items?.length ? (
            <KnowledgeMapCard map={knowledge as KnowledgeMap} />
          ) : (
            <p className="rounded-[28px] bg-card p-5 text-sm text-muted-foreground">
              {knowledge ? "Xarita hali bo'sh: bir nechta test yeching, mavzular shu yerda ko'rinadi." : 'Yuklanmoqda…'}
            </p>
          )}
          <button
            type="button"
            onClick={() => router.push('/tests/revision')}
            className="flex min-h-16 w-full cursor-pointer items-center justify-between gap-3 rounded-full bg-ink p-2 pl-6 font-bold text-white"
          >
            Zaif mavzulardan test
            <span className="flex size-12 items-center justify-center rounded-full bg-lilac text-[var(--text-primary)]">
              <ArrowRight className="size-5" />
            </span>
          </button>
        </div>
      </ModernAppLayout>
    );
  }

  if (result) {
    const masteryEntries = Object.entries(result.mastery_map || {});
    return (
      <ModernAppLayout>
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
      </ModernAppLayout>
    );
  }

  if (loading || scoring) {
    return (
      <ModernAppLayout>
        <div className="flex min-h-[60vh] items-center justify-center">
          <div className="text-center">
            <Loader2 className="mx-auto size-8 animate-spin text-muted-foreground" />
            <p className="mt-3 text-sm text-muted-foreground">
              {scoring ? "Natijalar hisoblanmoqda..." : "Diagnostika tayyorlanmoqda..."}
            </p>
          </div>
        </div>
      </ModernAppLayout>
    );
  }

  if (items.length === 0) return null;

  const item = items[current];

  return (
    <ModernAppLayout>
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

        <Card className="rounded-[32px]">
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
                'flex w-full cursor-pointer items-center gap-3 rounded-3xl border-2 p-4 text-left',
                selected === option.id
                  ? 'border-[var(--text-primary)] bg-lilac'
                  : 'border-transparent bg-card',
              )}
            >
              <div className={cn(
                'flex size-6 shrink-0 items-center justify-center rounded-full border text-xs font-medium',
                selected === option.id ? 'border-transparent bg-ink text-white' : 'border-muted-foreground/30',
              )}>
                {selected === option.id && <CheckCircle2 className="size-4" />}
              </div>
              <span className="text-sm" dangerouslySetInnerHTML={{ __html: option.text }} />
            </button>
          ))}
        </div>

        <Button
          className="h-14 w-full rounded-full bg-ink text-base font-bold text-white"
          disabled={selected === null}
          onClick={handleNext}
        >
          {current + 1 < items.length ? 'Keyingi savol' : 'Yakunlash'}
          <ArrowRight className="ml-2 size-4" />
        </Button>
      </div>
    </ModernAppLayout>
  );
}
