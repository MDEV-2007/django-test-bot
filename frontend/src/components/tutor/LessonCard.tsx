'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { Check, GraduationCap, Loader2, PartyPopper, Plus, RotateCcw, Target, X } from 'lucide-react';
import { toast } from 'sonner';
import { MentorMessage } from '@/components/MentorMessage';
import { lessonApi, type Lesson } from '@/lib/tutor';
import { cn } from '@/lib/utils';

/** Interaktiv dars: tushuntirish -> bank savoli bilan tekshiruv -> fikr. Holat serverda
 *  (tutor/lessons.py); bu yerda faqat ko'rsatiladi. Javob kaliti serverdan kelmaydi. */
export default function LessonCard({
  lesson: initial, onClose, onChange, onNewLesson, starting = false,
}: {
  lesson: Lesson;
  onClose: () => void;
  /** Ota sahifa dars tugaganini bilsin ("Dars boshlash" qayta ochiladi). */
  onChange?: (lesson: Lesson) => void;
  onNewLesson?: () => void;
  starting?: boolean;
}) {
  const [lesson, setLessonState] = useState(initial);
  const setLesson = (l: Lesson) => {
    setLessonState(l);
    onChange?.(l);
  };
  const [busy, setBusy] = useState(false);
  const [picked, setPicked] = useState<number | null>(null);
  const shownAt = useRef(Date.now());

  useEffect(() => {
    if (lesson.state === 'awaiting_answer') shownAt.current = Date.now();
  }, [lesson.state, lesson.question?.id]);

  async function run(fn: () => Promise<Lesson>) {
    setBusy(true);
    try {
      setLesson(await fn());
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Xatolik yuz berdi');
    } finally {
      setBusy(false);
    }
  }

  async function answer(optionId: number) {
    setPicked(optionId);
    const secs = Math.min(3600, Math.round((Date.now() - shownAt.current) / 1000));
    await run(() => lessonApi.answer(lesson.id, optionId, secs));
  }

  const result = lesson.result;
  const done = lesson.state === 'completed' || lesson.state === 'needs_revision';
  const accuracy = lesson.checks.total ? Math.round((lesson.checks.correct / lesson.checks.total) * 100) : 0;

  return (
    <section aria-label={`Dars: ${lesson.topic.title}`} className="rounded-2xl border border-[var(--ps-green-deep)]/30 bg-[var(--ps-paper)] p-4">
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="flex items-center gap-1.5 text-[12px] font-semibold text-[var(--ps-green-deep)]">
            <GraduationCap className="size-4" aria-hidden /> Dars · {lesson.step}/{lesson.total_steps}-qism
          </p>
          <h3 className="ps-display mt-0.5 truncate text-[18px]">{lesson.topic.title}</h3>
          <p className="mt-1 text-[11.5px] text-[var(--text-secondary)]" title={lesson.strategy.reason}>
            Usul: <span className="font-semibold text-foreground">{lesson.strategy.label}</span>
            {lesson.strategy.reason ? ` — ${lesson.strategy.reason}` : ''}
          </p>
        </div>
        <button type="button" onClick={onClose} aria-label="Darsni yopish" className="flex size-8 shrink-0 cursor-pointer items-center justify-center rounded-full hover:bg-black/5 dark:hover:bg-white/10">
          <X className="size-4" />
        </button>
      </header>

      <div className="mt-3 text-[13.5px] leading-relaxed">
        {lesson.explanation && <MentorMessage text={lesson.explanation} />}
        {lesson.explanation && lesson.explanation_by === 'rules' && (
          <p className="mt-2 text-[11px] text-[var(--text-muted)]">AI hozir mavjud emas — tushuntirish dars materialidan olindi.</p>
        )}
        {lesson.feedback && <MentorMessage text={lesson.feedback} />}

        {result && !result.duplicate && !done && (
          <p role="status" className={cn('mt-2 rounded-xl px-3 py-2 text-[12.5px] font-semibold', result.is_correct ? 'bg-[var(--ps-green)]/20' : 'bg-[var(--ps-coral)]/15')}>
            {result.is_correct ? "To'g'ri! Bu javob bilim modelingizga yozildi." : "Noto'g'ri. Keling, boshqa usulda tushuntiraman."}
          </p>
        )}

        {lesson.state === 'awaiting_answer' && lesson.question && (
          <div className="mt-3">
            <p className="font-semibold">{lesson.question.body}</p>
            {lesson.question.image_url && (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={lesson.question.image_url} alt="Savol rasmi" className="mt-2 max-h-56 rounded-xl" />
            )}
            <div className="mt-2 grid gap-2" role="group" aria-label="Javob variantlari">
              {lesson.question.options.map((o) => (
                <button
                  key={o.id}
                  type="button"
                  disabled={busy}
                  onClick={() => answer(o.id)}
                  className={cn(
                    'cursor-pointer rounded-xl border border-[var(--border)] px-3 py-2 text-left text-[13px] transition hover:border-[var(--ps-green-deep)] disabled:cursor-wait',
                    picked === o.id && busy && 'border-[var(--ps-green-deep)]',
                  )}
                >
                  {o.text}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      <footer className="mt-3 flex flex-wrap items-center gap-2">
        {lesson.state === 'in_progress' && (
          <button type="button" disabled={busy} onClick={() => run(() => lessonApi.check(lesson.id))} className="ps-btn-ink flex cursor-pointer items-center gap-1.5 rounded-full px-4 py-2 text-[13px] font-semibold disabled:opacity-50">
            {busy ? <Loader2 className="size-4 animate-spin" /> : <Check className="size-4" />} Tushundim, tekshirib ko&apos;r
          </button>
        )}
        {lesson.state === 'feedback' && (
          <button type="button" disabled={busy} onClick={() => run(() => lessonApi.next(lesson.id))} className="ps-btn-ink flex cursor-pointer items-center gap-1.5 rounded-full px-4 py-2 text-[13px] font-semibold disabled:opacity-50">
            {busy && <Loader2 className="size-4 animate-spin" />} Keyingi qism
          </button>
        )}
      </footer>

      {done && (
        <div role="status" className={cn('mt-3 rounded-2xl p-4', lesson.state === 'completed' ? 'bg-[var(--ps-green)]/15' : 'bg-[var(--ps-orange)]/15')}>
          <p className="flex items-center gap-2 text-[15px] font-semibold">
            {lesson.state === 'completed'
              ? <><PartyPopper className="size-5 text-[var(--ps-green-deep)]" aria-hidden /> Dars yakunlandi!</>
              : <><RotateCcw className="size-5" aria-hidden /> Bu mavzuni yana mashq qilish kerak</>}
          </p>
          <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
            Tekshiruv savollari: {lesson.checks.correct}/{lesson.checks.total} to&apos;g&apos;ri ({accuracy}%).
            {' '}Javoblaringiz bilim modelingizga yozildi — mavzu holati natijalar sahifasida yangilanadi.
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            {(lesson.practice_href || lesson.revision_href) && (
              <Link href={(lesson.practice_href || lesson.revision_href)!} className="ps-btn-ink flex items-center gap-1.5 rounded-full px-4 py-2 text-[13px] font-semibold">
                <Target className="size-4" aria-hidden />
                {lesson.state === 'completed' ? 'Mustahkamlash: 5 ta mashq' : 'Mavzuni mashq bilan takrorlash'}
              </Link>
            )}
            {onNewLesson && (
              <button type="button" disabled={starting} onClick={onNewLesson} className="ps-chip flex cursor-pointer items-center gap-1.5 disabled:opacity-50">
                {starting ? <Loader2 className="size-3.5 animate-spin" /> : <Plus className="size-3.5" />} Keyingi dars
              </button>
            )}
            <button type="button" onClick={onClose} className="ps-chip cursor-pointer">Chatga qaytish</button>
          </div>
        </div>
      )}
    </section>
  );
}
