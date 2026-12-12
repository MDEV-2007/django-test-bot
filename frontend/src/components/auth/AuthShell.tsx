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
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between gap-2 py-2">
        <Link href="/" aria-label="Bosh sahifa" className="flex items-center gap-2.5 text-lg font-bold">
          <BrandMark size={40} rounded="rounded-full" />
          <span data-no-translit>Ilm<span className="text-teal-ink">Ildizi</span></span>
        </Link>
        <span className="rounded-full bg-[var(--surface-card)] px-3 py-1.5">
          <ScriptToggle />
        </span>
      </header>

      <div className="mx-auto my-auto grid w-full max-w-6xl items-center gap-8 py-6 lg:grid-cols-12">
        {/* Chap ustun — brend paneli (desktop) */}
        <motion.div
          className="hidden flex-col items-center gap-6 self-stretch rounded-[32px] bg-lilac p-8 lg:col-span-7 lg:flex"
          initial={{ opacity: 0, x: -16 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: dur.slow, ease: easeOut }}
        >
          <div className="relative my-auto size-56 overflow-hidden rounded-full bg-white/50 xl:size-64 dark:bg-white/10">
            <Image src="/images/ildizbek/hero.webp" alt="Ildizbek — IlmIldizi maskoti" fill sizes="256px" className="object-contain object-bottom px-[8%] pt-[10%]" />
          </div>
          <div className="w-full">
            <h2 className="ps-display text-[2.5rem]">Bilim ildizdan o&apos;sadi.</h2>
            <ul className="mt-4 space-y-2">
              {points.map((p) => (
                <li key={p.text} className="flex items-center gap-3 text-[13px] font-semibold leading-snug">
                  <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-ink text-white">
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
          className="mx-auto w-full max-w-[460px] lg:col-span-5"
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

          <div className="lg:rounded-[32px] lg:bg-[var(--surface-card)] lg:p-8">
            <div className="mb-6 hidden lg:block">
              <h1 className="ps-display text-[32px] font-bold">{title}</h1>
              <p className="mt-2 text-[14px] text-[var(--text-muted)]">{description}</p>
            </div>
            {children}
          </div>

          {footer && (
            <div className="mt-5 text-center text-[13.5px] font-medium text-[var(--text-secondary)]">{footer}</div>
          )}
        </motion.div>
      </div>

      <footer className="mx-auto w-full max-w-6xl py-2 text-center text-[12px] text-[var(--text-muted)]">
        © 2026 IlmIldizi EdTech · Barcha ma&apos;lumotlar shifrlangan holda saqlanadi
      </footer>
    </div>
  );
}
