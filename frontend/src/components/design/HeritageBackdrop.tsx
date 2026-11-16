import Image from 'next/image';

/**
 * Registon manzarasi — sahifa hero'lari uchun umumiy fon (landing bilan bir xil rasm).
 * Ota element `ps-dash-hero` klassiga ega bo'lishi kerak (yumaloq karta, padding, isolate).
 * `flip` — matn o'ngda, rasm (binolar) chapda bo'lgan hero'lar uchun (masalan, profil).
 */
export function HeritageBackdrop({ flip = false }: { flip?: boolean }) {
  return (
    <div aria-hidden className={flip ? 'ps-dash-hero-bg ps-dash-hero-bg--flip' : 'ps-dash-hero-bg'}>
      <Image
        src="/images/landing/registon-hero.webp"
        alt=""
        fill
        priority
        sizes="(min-width: 1024px) 75vw, 100vw"
        className="object-cover"
      />
    </div>
  );
}
