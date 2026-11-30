import { Bot } from 'lucide-react';

/** Under any AI-written explanation that no teacher has checked: the student must know it can be wrong. */
export default function AiExplanationNote() {
  return (
    <p className="flex items-center gap-1.5 text-[11px] font-medium text-[var(--text-muted)]">
      <Bot className="size-3.5 shrink-0" aria-hidden />
      AI izohi — o&apos;qituvchi tekshirmagan, xato bo&apos;lishi mumkin. Darslik bilan solishtiring.
    </p>
  );
}
