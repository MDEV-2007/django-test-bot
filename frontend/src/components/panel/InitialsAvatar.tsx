import { cn } from '@/lib/utils';

/* Round pastel avatar with initials (the "UI" / "PD" circles of the panel design). The colour
   comes from the name, so the same person always gets the same colour. */
const PALETTE = [
  'bg-violet-100 text-violet-700',
  'bg-orange-100 text-orange-700',
  'bg-pink-100 text-pink-700',
  'bg-indigo-100 text-indigo-700',
  'bg-emerald-100 text-emerald-700',
  'bg-sky-100 text-sky-700',
];

export default function InitialsAvatar({ name, className }: { name: string; className?: string }) {
  const clean = (name || '?').trim();
  const parts = clean.split(/\s+/).filter(Boolean);
  const initials = (parts.length > 1 ? parts[0][0] + parts[1][0] : clean.slice(0, 2)).toUpperCase();
  let h = 0;
  for (const ch of clean) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return (
    <span aria-hidden className={cn('inline-flex size-8 shrink-0 items-center justify-center rounded-full text-[11px] font-bold', PALETTE[h % PALETTE.length], className)}>
      {initials}
    </span>
  );
}
