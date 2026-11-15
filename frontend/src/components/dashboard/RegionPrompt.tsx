'use client';

import { useEffect, useState } from 'react';
import { MapPin, X } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import { useAuthStore } from '@/lib/auth-store';
import { REGIONS, REGION_REWARD_COINS } from '@/lib/regions';

/* Hududi yo'q o'quvchiga bir martalik kartochka. "Keyinroq" — 7 kundan keyin yana chiqadi.
   Majburiy emas: soxta hudud tanlanmasligi uchun bosim qilinmaydi. */
const DISMISS_KEY = 'ilm_region_prompt_dismissed_at';
const SNOOZE_MS = 7 * 24 * 3600 * 1000;

export default function RegionPrompt() {
  const user = useAuthStore((s) => s.user);
  const [hidden, setHidden] = useState(true);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const at = Number(localStorage.getItem(DISMISS_KEY) || 0);
    setHidden(Date.now() - at < SNOOZE_MS);
  }, []);

  if (!user || user.region || hidden) return null;

  async function choose(region: string) {
    setBusy(true);
    try {
      const res = await apiFetch<{ region_reward?: number; profile: typeof user }>('/api/auth/profile/', {
        method: 'PATCH', body: JSON.stringify({ region }),
      });
      if (res.profile) useAuthStore.getState().setUser(res.profile);
      toast.success(res.region_reward ? `Rahmat! +${res.region_reward} tanga` : 'Saqlandi');
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Saqlanmadi');
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="ps-card relative !rounded-[28px] p-4 sm:p-5">
      <button type="button" aria-label="Keyinroq" onClick={() => { localStorage.setItem(DISMISS_KEY, String(Date.now())); setHidden(true); }}
        className="absolute right-3 top-3 rounded-full p-1.5 text-[var(--text-muted)] hover:bg-[var(--ps-neutral)]">
        <X className="size-4" />
      </button>
      <div className="flex items-center gap-3 pr-8">
        <span className="inline-flex size-10 shrink-0 items-center justify-center rounded-full bg-[var(--ps-green)] text-white">
          <MapPin className="size-5" />
        </span>
        <div>
          <p className="text-[15px] font-bold">Qaysi viloyatdansiz?</p>
          <p className="text-[12.5px] text-[var(--text-muted)]">
            Viloyatingizdagi takliflarni ko&apos;rasiz. Birinchi marta tanlaganingizda +{REGION_REWARD_COINS} tanga.
          </p>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {REGIONS.map((r) => (
          <button key={r} type="button" disabled={busy} onClick={() => choose(r)}
            className="rounded-full bg-[var(--ps-neutral)] px-3 py-1.5 text-[12.5px] font-bold hover:-translate-y-0.5 disabled:opacity-50">
            {r}
          </button>
        ))}
      </div>
    </section>
  );
}
