import Image from 'next/image';

// Maketdagi 39-ekran: skelet, maslahat kartasi va cheksiz chiziq (soxta foiz yo'q).
export default function Loading() {
  return (
    <div role="status" aria-label="Yuklanmoqda" className="mx-auto w-full max-w-md space-y-4 p-4">
      <div className="flex items-center gap-3">
        <span className="size-12 rounded-full bg-[var(--surface-card)]" />
        <span className="flex-1 space-y-2">
          <span className="block h-3.5 w-36 rounded-full bg-[var(--surface-card)]" />
          <span className="block h-2.5 w-24 rounded-full bg-[var(--surface-card)]" />
        </span>
      </div>
      <div className="h-48 animate-pulse rounded-[32px] bg-lilac/50" />
      <div className="grid grid-cols-2 gap-3">
        <div className="h-32 animate-pulse rounded-3xl bg-[var(--surface-card)]" />
        <div className="h-32 animate-pulse rounded-3xl bg-[var(--surface-card)]" />
      </div>
      <div className="flex items-center gap-4 rounded-3xl bg-ink p-4 text-white">
        <Image src="/images/ildizbek/happy.webp" alt="" width={64} height={64} className="size-16 rounded-full bg-white/10" />
        <p className="text-sm">
          <span className="block text-[11px] font-bold uppercase text-butter">Bilasizmi?</span>
          Seriyani uzmang: har kuni bitta test ham yetarli.
        </p>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-[var(--surface-card)]">
        <span className="block h-full w-1/2 animate-pulse rounded-full bg-ink" />
      </div>
    </div>
  );
}
