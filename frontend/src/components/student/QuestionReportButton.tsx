'use client';

import { useState } from 'react';
import { Flag } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';

const REASONS: [string, string][] = [
  ['wrong_answer', "To'g'ri javob noto'g'ri belgilangan"],
  ['no_correct', "To'g'ri variant yo'q yoki bir nechta"],
  ['typo', 'Imlo yoki matn xatosi'],
  ['off_topic', 'Mavzuga mos emas'],
  ['other', 'Boshqa'],
];

/** "Savolda xato bor" — o'quvchi xabari panelda (Savol xatolari) ko'rib chiqiladi. */
export default function QuestionReportButton({ questionId }: { questionId: number }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('');
  const [message, setMessage] = useState('');
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);

  if (sent) {
    return <p className="mt-3 text-[12.5px] font-semibold text-[var(--text-muted)]">Rahmat! Xabaringiz ko&apos;rib chiqiladi.</p>;
  }

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="mt-3 inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-[var(--text-muted)] underline-offset-2 hover:underline"
      >
        <Flag className="size-3.5" /> Savolda xato bormi?
      </button>
    );
  }

  const submit = async () => {
    if (!reason) {
      toast.error('Sababni tanlang.');
      return;
    }
    setSending(true);
    try {
      await apiFetch(`/api/tests/questions/${questionId}/report/`, {
        method: 'POST',
        body: JSON.stringify({ reason, message }),
      });
      setSent(true);
    } catch (e) {
      toast.error(e instanceof Error && e.message ? e.message : "Xabarni yuborib bo'lmadi.");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="mt-3 space-y-2 rounded-tile bg-[var(--ps-neutral)] p-3">
      <label className="block text-[12px] font-bold text-[var(--text-secondary)]" htmlFor={`report-reason-${questionId}`}>
        Qanday xato?
      </label>
      <select
        id={`report-reason-${questionId}`}
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        className="w-full rounded-lg border border-black/10 bg-[var(--ps-paper)] px-3 py-2 text-[13px]"
      >
        <option value="">Tanlang…</option>
        {REASONS.map(([key, label]) => (
          <option key={key} value={key}>{label}</option>
        ))}
      </select>
      <textarea
        value={message}
        onChange={(e) => setMessage(e.target.value.slice(0, 500))}
        placeholder="Izoh (ixtiyoriy): to'g'ri javob, manba…"
        rows={2}
        aria-label="Izoh"
        className="w-full rounded-lg border border-black/10 bg-[var(--ps-paper)] px-3 py-2 text-[13px]"
      />
      <div className="flex gap-2">
        <button type="button" onClick={submit} disabled={sending} className="ps-btn ps-btn-ink !min-h-9 px-4 text-[13px]">
          {sending ? 'Yuborilmoqda…' : 'Yuborish'}
        </button>
        <button type="button" onClick={() => setOpen(false)} className="text-[13px] font-semibold text-[var(--text-muted)]">
          Bekor qilish
        </button>
      </div>
    </div>
  );
}
