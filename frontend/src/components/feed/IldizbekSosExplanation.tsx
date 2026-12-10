'use client';

import { useState } from 'react';
import { Loader2, Lock, ThumbsDown, ThumbsUp } from 'lucide-react';
import { toast } from 'sonner';

import { MentorMessage } from '@/components/MentorMessage';
import Ildizbek from '@/components/ildizbek/Ildizbek';
import { apiFetch } from '@/lib/api-client';
import { cn } from '@/lib/utils';

/** Server: tutor/sos.py public_view. Javob kalitini ochadi, shuning uchun faqat ovoz bergan
 *  (yoki vaqti kelgan muallif) `text` oladi; qolganlarga `locked`. */
export type SosAiExplanation =
  | { locked: true }
  | { missing: true }
  | { text: string; helpful: number; not_helpful: number; user_feedback?: boolean | null };

export default function IldizbekSosExplanation({ postId, value, onChange }: {
  postId: number;
  value: SosAiExplanation;
  onChange: (v: SosAiExplanation) => void;
}) {
  const [busy, setBusy] = useState(false);

  async function call(path: string, body?: object) {
    setBusy(true);
    try {
      const res = await apiFetch<{ ai_explanation: SosAiExplanation }>(`/api/tutor/sos/${postId}/${path}`, {
        method: 'POST',
        body: body ? JSON.stringify(body) : undefined,
      });
      onChange(res.ai_explanation);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Ildizbek hozir javob bera olmadi");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-label="Ildizbek tushuntirishi" className="mt-4 rounded-card border border-[var(--border)] bg-[var(--ps-neutral)] p-4">
      <div className="flex items-center gap-2 text-[12px] font-black uppercase tracking-wider text-[var(--text-secondary)]">
        <Ildizbek mood="happy" size={24} animate={false} />
        Ildizbek tushuntirishi
        <span className="font-semibold normal-case tracking-normal text-[var(--text-muted)]">· AI, xato qilishi mumkin</span>
      </div>

      {'locked' in value && (
        <p className="mt-2 flex items-center gap-2 text-[13.5px] text-[var(--text-secondary)]">
          <Lock className="size-4 shrink-0" aria-hidden /> Ovoz bering — Ildizbek nega shu javob to&apos;g&apos;ri ekanini tushuntiradi.
        </p>
      )}

      {'missing' in value && (
        <button
          type="button"
          disabled={busy}
          onClick={() => call('')}
          className="mt-2.5 inline-flex cursor-pointer items-center gap-2 rounded-full bg-[var(--ps-ink-solid)] px-4 py-2 text-[12.5px] font-bold text-[var(--ps-on-ink)] disabled:opacity-60 dark:bg-[var(--ps-on-ink)] dark:text-[var(--ps-ink-solid)]"
        >
          {busy && <Loader2 className="size-4 animate-spin" aria-hidden />}
          {busy ? 'Ildizbek yozyapti…' : "Ildizbekdan tushuntirish so'rash"}
        </button>
      )}

      {'text' in value && (
        <>
          <div className="mt-2 text-[14px] leading-relaxed">
            <MentorMessage text={value.text} />
          </div>
          <div className="mt-3 flex items-center gap-2 text-[12px]">
            <span className="text-[var(--text-muted)]">Foydali bo&apos;ldimi?</span>
            {([true, false] as const).map((h) => (
              <button
                key={String(h)}
                type="button"
                disabled={busy}
                aria-pressed={value.user_feedback === h}
                onClick={() => call('feedback/', { helpful: h })}
                className={cn(
                  'inline-flex cursor-pointer items-center gap-1 rounded-full border border-[var(--border)] px-2.5 py-1 font-semibold disabled:opacity-60',
                  value.user_feedback === h ? 'bg-[var(--ps-ink-solid)] text-[var(--ps-on-ink)]' : 'bg-[var(--ps-paper)]',
                )}
              >
                {h ? <ThumbsUp className="size-3.5" aria-hidden /> : <ThumbsDown className="size-3.5" aria-hidden />}
                {h ? value.helpful : value.not_helpful}
                <span className="sr-only">{h ? 'Foydali' : 'Foydali emas'}</span>
              </button>
            ))}
          </div>
        </>
      )}
    </section>
  );
}
