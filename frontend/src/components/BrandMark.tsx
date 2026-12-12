/**
 * IlmIldizi logotipi: ikki asosiy ildiz, ikki xira ildizcha va "ildiz o'sadigan" tugun.
 * Raster ikonlar (favicon, PWA, og-image) shu chizmadan `scripts/make-icons.py` bilan yasaladi.
 */
export function BrandGlyph({ size = 24, strokeWidth = 2.3, className }: { size?: number; strokeWidth?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round" aria-hidden className={className}>
      <path d="M12 4.5v8" />
      <path d="M12 12.5c-.6 2.4-2.2 4.6-4.6 6.5" />
      <path d="M12 12.5c.6 2.4 2.2 4.6 4.6 6.5" />
      <path d="M10.9 15c-1.3-.2-2.6-.9-3.7-1.9" strokeOpacity=".5" />
      <path d="M13.1 15c1.3-.2 2.6-.9 3.7-1.9" strokeOpacity=".5" />
      <circle cx="12" cy="12.5" r="1.25" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function BrandMark({ size = 40, rounded = 'rounded-full' }: { size?: number; rounded?: string }) {
  return (
    <span role="img" aria-label="IlmIldizi" className={`flex shrink-0 items-center justify-center bg-teal-brand text-white ${rounded}`} style={{ width: size, height: size }}>
      <BrandGlyph size={Math.round(size * 0.6)} />
    </span>
  );
}

/** Belgi + so'z. `onDark` — to'q sidebar ustida. */
export function BrandLockup({ size = 40, onDark = false, className = '' }: { size?: number; onDark?: boolean; className?: string }) {
  return (
    <span className={`flex min-w-0 items-center gap-2.5 ${className}`}>
      <BrandMark size={size} />
      {/* Brend nomi alifbo almashganda ham o'zgarmaydi */}
      <span data-no-translit className={`font-heading truncate font-bold tracking-tight ${onDark ? 'text-white' : 'text-foreground'}`} style={{ fontSize: Math.round(size * 0.46) }}>
        Ilm<span className={onDark ? 'text-[#CFEFE3]' : 'text-teal-brand'}>Ildizi</span>
      </span>
    </span>
  );
}
