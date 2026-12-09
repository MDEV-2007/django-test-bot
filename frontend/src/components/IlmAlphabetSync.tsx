'use client';

import { useEffect, useMemo, useState } from 'react';
import { usePathname } from 'next/navigation';
import { useLanguageStore } from '@/lib/transliterate';
import { useAuthStore } from '@/lib/auth-store';
import {
  ILM_ALPHABET_ROLLOUT,
  ILM_ATTRS,
  createIlmDomSession,
  isAlphabetEnabled,
  isIlmPath,
  namesToKeep,
} from '@/lib/ilm-alphabet';

/* IlmIldizi yozuvini taqdim qatlamida qo'llaydi. Faqat quyidagi shartlar bajarilganda ishlaydi:
   - NEXT_PUBLIC_ILM_ALPHABET_ROLLOUT yoqilgan va foydalanuvchi rollout guruhiga kiradi;
   - joriy rejim Lotin (Kirill rejimi ScriptDomSync orqali ishlaydi, ikkisi bir vaqtda ishlamaydi);
   - sahifa talaba/ommaviy sahifa (/panel, /teacher, /ads-manager emas).
   Joriy foydalanuvchining ismi sahifaning istalgan joyida o'zgarmaydi; boshqa ismlar `data-no-translit` bilan.
   Shartlardan biri o'chsa, barcha o'zgartirilgan matnlar asl holiga qaytariladi. */

/** Joriy foydalanuvchi va sahifa uchun yangi lotin yoqilganmi (Kirill rejimidan qat'i nazar). ScriptToggle ham ishlatadi. */
export function useIlmAlphabetEnabled(): boolean {
  const user = useAuthStore((s) => s.user);
  const pathname = usePathname();
  // SSR va birinchi render bir xil bo'lishi uchun (hydration): saqlangan sessiya faqat mountdan keyin hisobga olinadi.
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  return (
    mounted &&
    isIlmPath(pathname) &&
    isAlphabetEnabled(ILM_ALPHABET_ROLLOUT, user ? { id: user.id, isAdmin: user.role === 'superadmin' } : null)
  );
}

export default function IlmAlphabetSync() {
  const script = useLanguageStore((s) => s.script);
  const user = useAuthStore((s) => s.user);
  const active = useIlmAlphabetEnabled() && script === 'latin';
  const keepKey = user ? [user.first_name, user.last_name, user.username].join(' ') : '';
  const keep = useMemo(() => namesToKeep(keepKey), [keepKey]);

  useEffect(() => {
    if (!active) return;
    const session = createIlmDomSession(keep);
    let applying = false;
    const run = (fn: () => void) => {
      applying = true;
      try { fn(); } finally { applying = false; }
    };

    const observer = new MutationObserver((mutations) => {
      if (applying) return;
      run(() => {
        for (const m of mutations) {
          if (m.type === 'characterData') session.text(m.target as unknown as Parameters<typeof session.text>[0]);
          else if (m.type === 'attributes' && m.attributeName) session.attr(m.target as unknown as Parameters<typeof session.attr>[0], m.attributeName);
          else m.addedNodes.forEach(session.walk);
        }
      });
    });
    // Root layout sahifa segmentlaridan oldin gidratatsiya qilinadi: DOM'ga darhol tegsak, hali
    // gidratatsiya qilinmagan sahifa matni mos kelmay qoladi (hydration mismatch). Shuning uchun
    // sahifa yuklanib, brauzer bo'shaganda boshlaymiz.
    let cancelled = false;
    let idleId: number | undefined;
    const start = () => {
      if (cancelled) return;
      run(() => session.walk(document.body));
      observer.observe(document.body, {
        subtree: true,
        childList: true,
        characterData: true,
        attributes: true,
        attributeFilter: [...ILM_ATTRS],
      });
    };
    const schedule = () => {
      idleId = window.requestIdleCallback
        ? window.requestIdleCallback(start, { timeout: 1500 })
        : window.setTimeout(start, 300);
    };
    if (document.readyState === 'complete') schedule();
    else window.addEventListener('load', schedule, { once: true });

    return () => {
      cancelled = true;
      window.removeEventListener('load', schedule);
      if (idleId !== undefined) {
        if (window.cancelIdleCallback) window.cancelIdleCallback(idleId);
        else window.clearTimeout(idleId);
      }
      observer.disconnect();
      session.restore();
    };
  }, [active, keep]);

  return null;
}
