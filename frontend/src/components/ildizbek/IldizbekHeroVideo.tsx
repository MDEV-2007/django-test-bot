'use client';

import { useRef } from 'react';
import { useReducedMotion } from 'motion/react';

/* Landing hero'dagi Ildizbek animatsiyasi (10 s, 720×720, ovozsiz).
   Video birinchi marta to'liq o'ynaydi (Ildizbek yuqoridan tushib keladi), keyin
   tushish qismi takrorlanmasligi uchun LOOP_FROM soniyadan aylanadi.
   "Kamroq harakat" sozlamasida faqat poster rasm ko'rsatiladi. */

const POSTER = '/images/ildizbek/hero-poster.webp';
const LOOP_FROM = 1;

export default function IldizbekHeroVideo({ className }: { className?: string }) {
  const reduce = useReducedMotion();
  const ref = useRef<HTMLVideoElement>(null);

  if (reduce) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={POSTER} alt="Ildizbek — IlmIldizi maskoti" className={className} />;
  }

  return (
    <video
      ref={ref}
      className={className}
      poster={POSTER}
      autoPlay
      muted
      playsInline
      preload="auto"
      aria-label="Ildizbek — IlmIldizi maskoti"
      onEnded={() => {
        const v = ref.current;
        if (!v) return;
        v.currentTime = LOOP_FROM;
        void v.play().catch(() => {});
      }}
    >
      <source src="/videos/ildizbek-hero.webm" type="video/webm" />
      <source src="/videos/ildizbek-hero.mp4" type="video/mp4" />
    </video>
  );
}
