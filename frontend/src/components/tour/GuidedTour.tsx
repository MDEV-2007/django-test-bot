'use client';

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ArrowLeft, ArrowRight, X } from 'lucide-react';
import { useTransliterate } from '@/lib/transliterate';
import { cn } from '@/lib/utils';

export type TourStep = {
  /** `data-tour="..."` qiymati. Element sahifada bo'lmasa qadam o'tkazib yuboriladi. */
  target: string;
  title: string;
  body: string;
};

const storageKey = (id: string) => `ilm-tour:${id}:v1`;
// Set when the user skips any tour: no other page then opens its tour on its own (audit UX-02).
const SKIPPED_ALL_KEY = 'ilm-tour:skipped-all:v1';
/** Sahifadagi "Qo'llanma" tugmasi turni qayta ishga tushirish uchun shu hodisani yuboradi. */
export const startTour = (id: string) => window.dispatchEvent(new CustomEvent('ilm-tour:start', { detail: id }));

type Box = { top: number; left: number; width: number; height: number };

// Bir xil nomli elementlar bo'lishi mumkin (masalan mobil va desktop nusxa): ko'rinib turganini olamiz.
const find = (target: string) =>
  Array.from(document.querySelectorAll<HTMLElement>(`[data-tour="${target}"]`)).find((el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  }) ?? null;

/**
 * Birinchi kirgan foydalanuvchi uchun qadamma-qadam qo'llanma: element atrofi yoritiladi,
 * strelkali izoh chiqadi, kerakli joyga o'zi aylantiradi. "Keyingi" / "Orqaga" bilan yoki
 * "O'tkazib yuborish" bilan butunlay yopiladi (qayta chiqmaydi).
 */
export default function GuidedTour({ id, steps, enabled = true }: { id: string; steps: TourStep[]; enabled?: boolean }) {
  const { t } = useTransliterate();
  const [active, setActive] = useState(false);
  const [list, setList] = useState<TourStep[]>([]);
  const [i, setI] = useState(0);
  const [box, setBox] = useState<Box | null>(null);
  const [tipH, setTipH] = useState(180);
  const tipRef = useRef<HTMLDivElement>(null);

  const begin = useCallback(() => {
    const present = steps.filter((s) => find(s.target));
    if (!present.length) return;
    setList(present);
    setI(0);
    setActive(true);
  }, [steps]);

  const finish = useCallback(() => {
    localStorage.setItem(storageKey(id), '1');
    setActive(false);
  }, [id]);

  const skip = useCallback(() => {
    localStorage.setItem(SKIPPED_ALL_KEY, '1');
    finish();
  }, [finish]);

  // Birinchi kirishda avtomatik, keyin faqat "Qo'llanma" tugmasi bilan.
  useEffect(() => {
    if (!enabled) return;
    const onStart = (e: Event) => {
      if ((e as CustomEvent).detail === id) begin();
    };
    window.addEventListener('ilm-tour:start', onStart);
    let timer: ReturnType<typeof setTimeout> | undefined;
    if (!localStorage.getItem(storageKey(id)) && !localStorage.getItem(SKIPPED_ALL_KEY)) timer = setTimeout(begin, 1200);
    return () => {
      window.removeEventListener('ilm-tour:start', onStart);
      if (timer) clearTimeout(timer);
    };
  }, [enabled, id, begin]);

  const step = list[i];

  // Qadam o'zgarganda elementga aylantirish
  useEffect(() => {
    if (!active || !step) return;
    find(step.target)?.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }, [active, step]);

  // Aylantirish/o'lcham o'zgarishida joyni kuzatish
  useEffect(() => {
    if (!active || !step) return;
    let raf = 0;
    const tick = () => {
      const el = find(step.target);
      if (el) {
        const r = el.getBoundingClientRect();
        setBox((p) =>
          p && Math.abs(p.top - r.top) < 0.5 && Math.abs(p.left - r.left) < 0.5 && Math.abs(p.width - r.width) < 0.5 && Math.abs(p.height - r.height) < 0.5
            ? p
            : { top: r.top, left: r.left, width: r.width, height: r.height },
        );
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [active, step]);

  useLayoutEffect(() => {
    if (tipRef.current) setTipH(tipRef.current.offsetHeight);
  }, [i, active, box]);

  useEffect(() => {
    if (!active) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') skip();
      else if (e.key === 'ArrowRight') setI((n) => Math.min(n + 1, list.length - 1));
      else if (e.key === 'ArrowLeft') setI((n) => Math.max(n - 1, 0));
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [active, list.length, finish, skip]);

  if (!active || !step || !box || typeof document === 'undefined') return null;

  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const PAD = 8;
  const tipW = Math.min(340, vw - 24);
  const below = vh - (box.top + box.height) - PAD;
  const above = box.top - PAD;
  const need = tipH + 24;
  const placement: 'bottom' | 'top' | 'dock' = below >= need ? 'bottom' : above >= need ? 'top' : 'dock';
  const left = Math.min(Math.max(box.left + box.width / 2 - tipW / 2, 12), vw - tipW - 12);
  const top =
    placement === 'bottom' ? box.top + box.height + PAD + 14 : placement === 'top' ? box.top - PAD - 14 - tipH : vh - tipH - 16;
  const arrowX = Math.min(Math.max(box.left + box.width / 2 - left, 22), tipW - 22);
  const last = i === list.length - 1;

  return createPortal(
    <div className="fixed inset-0 z-[200]" role="dialog" aria-modal="true" aria-label={t(step.title)}>
      {/* Yoritilgan joy: atrofi qoraytiriladi */}
      <div
        aria-hidden
        className="pointer-events-none fixed rounded-2xl ring-2 ring-white/80 transition-all duration-300 ease-out"
        style={{
          top: box.top - PAD,
          left: box.left - PAD,
          width: box.width + PAD * 2,
          height: box.height + PAD * 2,
          boxShadow: '0 0 0 9999px rgba(10, 30, 28, 0.62)',
        }}
      />

      <div
        ref={tipRef}
        className="ps-shell fixed rounded-2xl bg-[var(--ps-paper,#fff)] p-4 text-[var(--text-primary,#0c3b3a)] shadow-[0_24px_60px_-20px_rgba(0,0,0,0.55)] transition-all duration-300 ease-out"
        style={{ top, left, width: tipW }}
      >
        {placement !== 'dock' && (
          <span
            aria-hidden
            className={cn(
              'absolute size-4 rotate-45 bg-[var(--ps-paper,#fff)]',
              placement === 'bottom' ? '-top-1.5' : '-bottom-1.5',
            )}
            style={{ left: arrowX - 8 }}
          />
        )}

        <div className="flex items-start justify-between gap-3">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--text-muted,#6b7f7c)]">
            {i + 1} / {list.length}
          </p>
          <button
            type="button"
            onClick={skip}
            aria-label={t("O'tkazib yuborish")}
            className="-mr-1 -mt-1 flex size-7 cursor-pointer items-center justify-center rounded-full text-[var(--text-muted,#6b7f7c)] hover:bg-black/5"
          >
            <X className="size-4" />
          </button>
        </div>
        <h3 className="mt-1 text-[17px] font-bold leading-tight">{t(step.title)}</h3>
        <p className="mt-1.5 text-[13.5px] leading-relaxed text-[var(--text-secondary,#35524f)]">{t(step.body)}</p>

        <div className="mt-4 flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={skip}
            className={cn('cursor-pointer text-[12.5px] font-semibold text-[var(--text-muted,#6b7f7c)] hover:underline', last && 'invisible')}
          >
            {t("O'tkazib yuborish")}
          </button>
          <div className="flex items-center gap-2">
            {i > 0 && (
              <button
                type="button"
                onClick={() => setI(i - 1)}
                aria-label={t('Orqaga')}
                className="flex size-9 cursor-pointer items-center justify-center rounded-full border border-black/10 hover:bg-black/5"
              >
                <ArrowLeft className="size-4" />
              </button>
            )}
            <button
              type="button"
              onClick={() => (last ? finish() : setI(i + 1))}
              className="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-full bg-[var(--ps-ink-solid,#0c3b3a)] pl-4 pr-3 text-[13px] font-bold text-[var(--ps-on-ink,#fff)]"
            >
              {last ? t('Tushunarli') : t('Keyingi')}
              {!last && <ArrowRight className="size-4" />}
            </button>
          </div>
        </div>

        <div className="mt-3 flex justify-center gap-1.5" aria-hidden>
          {list.map((_, n) => (
            <span key={n} className={cn('h-1.5 rounded-full transition-all', n === i ? 'w-5 bg-[var(--ps-purple,#0b8a78)]' : 'w-1.5 bg-black/15')} />
          ))}
        </div>
      </div>
    </div>,
    document.body,
  );
}
