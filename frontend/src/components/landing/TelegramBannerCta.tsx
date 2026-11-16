'use client';

import React from 'react';
import { Send, Zap } from 'lucide-react';

const BOT_URL = 'https://t.me/ilmildiziuz_bot?start=landing_banner';

export default function TelegramBannerCta() {
  return (
    <section className="relative mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
      <div className="relative overflow-hidden rounded-3xl border border-white/12 bg-[var(--ps-ink)] p-8 sm:p-12 lg:p-14 text-white shadow-[0_24px_60px_rgba(0,0,0,0.18)]">
        {/* Ambient iOS Mesh Glows */}
        <div className="absolute -left-20 -bottom-20 size-80 rounded-full bg-[var(--ps-purple)]/25 blur-3xl pointer-events-none" />
        <div className="absolute right-0 -top-20 size-80 rounded-full bg-[var(--ps-green)]/20 blur-3xl pointer-events-none" />

        <div className="relative z-10 grid grid-cols-1 items-center gap-8 lg:grid-cols-12">
          <div className="lg:col-span-8 space-y-4">
            <div className="inline-flex items-center gap-2 rounded-full bg-white/10 border border-white/15 px-3.5 py-1.5 text-xs font-semibold text-[var(--ps-blue)] backdrop-blur-md">
              <Send className="size-3.5 -rotate-12 text-[var(--ps-blue)]" />
              <span>Telegram Mini App · Barcha qurilmalarda</span>
            </div>

            <h2 className="text-3xl sm:text-4xl lg:text-5xl font-bold text-white tracking-[-0.03em] leading-[1.12]">
              Birgina{' '}
              <span className="text-[var(--ps-green)] font-bold">/start</span>{' '}
              bosish orqali imtihonga tayyorgarlikni boshlang!
            </h2>

            <p className="max-w-2xl text-sm sm:text-base text-[#A79FB8] leading-relaxed font-normal pt-1">
              Hech qanday og&apos;ir dasturlarni yuklash shart emas. Telefoningizdagi sevimli Telegram orqali har kuni 20 daqiqa test yeching va{' '}
              <span className="rounded-md bg-[var(--ps-green)]/20 px-2 py-0.5 font-semibold text-[var(--ps-green)]">
                orzuingizdagi natijaga erishing.
              </span>
            </p>
          </div>

          <div className="lg:col-span-4 flex flex-col items-center lg:items-end justify-center">
            <a
              href={BOT_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="ios-spring group inline-flex w-full sm:w-auto min-w-[260px] items-center justify-center gap-3 rounded-full bg-white px-7 py-4 sm:py-4.5 shadow-[0_12px_32px_rgba(0,0,0,0.28)] hover:bg-[var(--ps-neutral)]"
            >
              <Send className="size-5.5 -rotate-12 text-[var(--ps-purple)] transition-transform group-hover:scale-110" />
              <span className="text-lg sm:text-xl font-bold tracking-tight text-[var(--ps-ink)]">
                @ilmildiziuz_bot
              </span>
            </a>

            <div className="mt-3.5 inline-flex items-center gap-1.5 rounded-full bg-[var(--text-secondary)] border border-white/10 px-4 py-1.5 text-xs font-semibold text-[#D6CFDF]">
              <Zap className="size-3.5 text-[var(--ps-orange)] fill-[var(--ps-orange)]" />
              <span>Telegram&apos;da hoziroq boshlang</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
