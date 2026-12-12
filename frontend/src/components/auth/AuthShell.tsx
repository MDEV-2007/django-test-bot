'use client';

import Image from 'next/image';
import Link from 'next/link';
import { motion } from 'motion/react';
import { BrandMark } from '@/components/BrandMark';
import { type LucideIcon } from 'lucide-react';
import ScriptToggle from '@/components/ScriptToggle';
import { dur, easeOut } from '@/lib/motion';

/* Kirish / ro'yxatdan o'tish qobig'i — dashboard bilan bir xil "Pastel Studio" uslubi */
export default function AuthShell({
  title,
  description,
  points,
  children,
  footer,
}: {
  title: string;
  description: string;
  points: { icon: LucideIcon; text: string }[];
  children: React.ReactNode;
  footer?: React.ReactNode;
}) {
  return (
    <div className="theme-pastel relative flex min-h-[100svh] flex-1 flex-col justify-between overflow-x-clip p-4 sm:p-6">
      {/* Yuqori qator */}
      <header className="mx-auto flex w-full max-w-[920px] items-center justify-between gap-2 py-1">
        <Link href="/" aria-label="Bosh sahifa" className="flex items-center gap-2.5 text-lg font-bold">
          <BrandMark size={40} rounded="rounded-full" />
          <span data-no-translit>Ilm<span className="text-teal-ink">Ildizi</span></span>
        </Link>
        <span className="rounded-full bg-[var(--surface-card)] px-3 py-1.5">
          <ScriptToggle />
        </span>
      </header>

      <div className="mx-auto my-auto grid w-full max-w-[920px] items-center gap-5 py-4 lg:grid-cols-[minmax(0,1fr)_420px] lg:items-stretch">
        {/* Chap ustun — brend paneli (desktop): maketdagi ravoq va suzuvchi yorliqlar */}
        <motion.div
          className="hidden flex-col gap-5 rounded-[32px] bg-lilac p-6 lg:flex"
          initial={{ opacity: 0, x: -16 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: dur.slow, ease: easeOut }}
        >
          <div className="relative flex min-h-48 flex-1 items-end justify-center">
            <div aria-hidden className="absolute inset-y-0 left-1/2 w-60 -translate-x-1/2 rounded-b-3xl rounded-t-full bg-white/55 ring-8 ring-white/25 dark:bg-white/10 dark:ring-white/5" />
            <div className="relative h-full max-h-60 w-56">
              <Image src="/images/ildizbek/hero.webp" alt="Ildizbek — IlmIldizi maskoti" fill sizes="224px" className="object-contain object-bottom drop-shadow-[0_18px_18px_rgba(22,22,29,0.18)]" />
            </div>
            <span className="absolute left-0 top-6 -rotate-6 rounded-full bg-butter px-3 py-1.5 text-[12px] font-bold shadow-[0_10px_20px_-12px_rgba(22,22,29,0.5)]">DTM · Milliy sertifikat</span>
            <span className="absolute bottom-6 right-0 rotate-3 rounded-full bg-mint px-3 py-1.5 text-[12px] font-bold shadow-[0_10px_20px_-12px_rgba(22,22,29,0.5)]">60s shpargalkalar</span>
          </div>
          <div>
            <h2 className="ps-display text-[2rem]">
              Bilim <span className="rounded-xl bg-butter px-2">ildizdan</span> o&apos;sadi.
            </h2>
            <ul className="mt-4 space-y-2">
              {points.map((p) => (
                <li key={p.text} className="flex items-center gap-3 rounded-2xl bg-white/60 p-2 pr-3 text-[12.5px] font-semibold leading-snug dark:bg-white/[0.07]">
                  <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-ink text-white">
                    <p.icon className="size-4" />
                  </span>
                  {p.text}
                </li>
              ))}
            </ul>
          </div>
        </motion.div>

        {/* O'ng ustun — forma kartasi */}
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: dur.slow, ease: easeOut, delay: 0.05 }}
          className="mx-auto flex w-full max-w-[420px] flex-col"
        >
          {/* Mobil: maketdagi lilac salomlashuv kartasi */}
          <div className="relative mb-4 flex min-h-40 overflow-hidden rounded-[32px] bg-lilac lg:hidden">
            <div className="relative z-10 flex-1 p-5">
              <h1 className="ps-display text-[1.75rem] font-bold leading-tight">{title}</h1>
              <p className="mt-2 text-[13px]">{description}</p>
            </div>
            <div className="relative mr-3 mt-4 w-32 shrink-0 self-end overflow-hidden rounded-t-full bg-white/40 dark:bg-white/10">
              <Image src="/images/ildizbek/hero.webp" alt="" width={256} height={256} className="h-32 w-full object-contain object-bottom" />
            </div>
          </div>

          <div className="lg:flex-1 lg:rounded-[32px] lg:bg-[var(--surface-card)] lg:p-6">
            <div className="mb-4 hidden lg:block">
              <h1 className="ps-display text-[26px] font-bold">{title}</h1>
              <p className="mt-1 text-[13px] text-[var(--text-muted)]">{description}</p>
            </div>
            {children}
          </div>

          {footer && (
            <div className="mt-3 text-center text-[13.5px] font-medium text-[var(--text-secondary)]">{footer}</div>
          )}
        </motion.div>
      </div>

      <footer className="mx-auto w-full max-w-[920px] py-1 text-center text-[12px] text-[var(--text-muted)]">
        © 2026 IlmIldizi EdTech · Barcha ma&apos;lumotlar shifrlangan holda saqlanadi
      </footer>
    </div>
  );
}
