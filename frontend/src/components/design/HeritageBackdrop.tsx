import type React from 'react';
import Image from 'next/image';

/**
 * Registon manzarasi — sahifa hero'lari uchun umumiy fon (landing bilan bir xil rasm).
 * Ota element `ps-dash-hero` klassiga ega bo'lishi kerak (yumaloq karta, padding, isolate).
 * `flip` — matn o'ngda bo'lgan hero'lar uchun: parda o'ng tomondan (masalan, profil).
 * `mirror` — faqat rasmni ko'zgulaydi, parda chapda qoladi (asosiy obyekt o'ngga o'tadi).
 * `src` — boshqa rasm (masalan, Arena uchun alohida sahna).
 * `focus` — mobile/planshetda (karta baland va tor) rasmning qaysi nuqtasi markazda turishi,
 *   CSS object-position ko'rinishida, masalan '30% 35%'. Asosiy obyekt kesilib qolmasin uchun.
 */
export function HeritageBackdrop({
  flip = false,
  mirror = false,
  src = '/images/landing/registon-hero.webp',
  focus,
}: {
  flip?: boolean;
  mirror?: boolean;
  src?: string;
  focus?: string;
}) {
  const cls = ['ps-dash-hero-bg', flip && 'ps-dash-hero-bg--flip', mirror && 'ps-dash-hero-bg--mirror']
    .filter(Boolean)
    .join(' ');
  return (
    <div
      aria-hidden
      className={cls}
      style={focus ? ({ '--hero-focus': focus } as React.CSSProperties) : undefined}
    >
      <Image
        src={src}
        alt=""
        fill
        priority
        sizes="(min-width: 1024px) 75vw, 100vw"
        className="object-cover"
      />
    </div>
  );
}
