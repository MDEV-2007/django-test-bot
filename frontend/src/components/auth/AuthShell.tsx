'use client';

import Image from 'next/image';
import Link from 'next/link';
import { motion } from 'motion/react';
import { BrandMark } from '@/components/BrandMark';
import { ChevronLeft, ShieldCheck, type LucideIcon } from 'lucide-react';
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
        <Link href="/" className="ps-chip transition-transform hover:-translate-x-0.5">
          <ChevronLeft className="size-4" /> Bosh sahifa
        </Link>
        <span className="ps-chip">
          <ShieldCheck className="size-3.5 text-[var(--ps-green)]" /> IlmIldizi ID · xavfsiz kirish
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
          <span className="flex items-center gap-2.5 self-start text-xl font-bold">
            <BrandMark size={44} rounded="rounded-full" />
            <span data-no-translit>Ilm<span className="text-teal-ink">Ildizi</span></span>
          </span>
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
          <div className="ps-card relative overflow-hidden !rounded-hero p-6 sm:p-8">
            <div aria-hidden className="pointer-events-none absolute -right-14 -top-14 size-40 rounded-full bg-[var(--ps-purple)] opacity-15" />
            <div className="relative mb-6">
              <span className="inline-flex size-14 items-center justify-center rounded-tile bg-[var(--ps-neutral)] ring-4 ring-[var(--ps-lilac)]">
                <BrandMark size={40} rounded="rounded-tile" />
              </span>
              <h1 className="ps-display mt-5 text-[32px] sm:text-[38px]">{title}</h1>
              <p className="mt-2 text-[14px] text-[var(--text-muted)]">{description}</p>
            </div>
            <div className="relative">{children}</div>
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
