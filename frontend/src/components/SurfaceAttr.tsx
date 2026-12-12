'use client';

import { useEffect } from 'react';
import { usePathname } from 'next/navigation';
import { surfaceFor } from '@/lib/surface';

/* Keeps <html data-surface> right across client navigation (brand.css is scoped to it). */
export default function SurfaceAttr() {
  const pathname = usePathname();
  useEffect(() => {
    document.documentElement.dataset.surface = surfaceFor(pathname);
  }, [pathname]);
  return null;
}
