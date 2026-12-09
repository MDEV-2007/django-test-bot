'use client';

import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { usePathname } from 'next/navigation';
import { MapPin, X } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import { useAuthStore } from '@/lib/auth-store';
import { REGIONS, REGION_REWARD_COINS } from '@/lib/regions';
import { UZ_MAP_PATHS, UZ_MAP_CENTERS, UZ_MAP_VIEWBOX } from '@/lib/uz-map';

/* Hududi yo'q o'quvchiga modal oyna. Viloyat tanlanmaguncha har 5 daqiqada qayta chiqadi;
   tanlangach profil (backend) ga saqlanadi va user.region to'lgani uchun boshqa chiqmaydi. */
const SHOWN_KEY = 'ilm_region_prompt_shown_at';
const EVERY_MS = 5 * 60 * 1000;
const FIRST_DELAY_MS = 4000;
const SKIP_PATHS = ['/login', '/register', '/panel', '/teacher', '/ads', '/tests/'];

const pageLoadedAt = typeof window === 'undefined' ? 0 : Date.now();

export default function RegionPrompt() {
  const user = useAuthStore((s) => s.user);
  const pathname = usePathname() || '';
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);
  const [hover, setHover] = useState<string | null>(null);
  const needs = !!user && !user.region && !SKIP_PATHS.some((p) => pathname.startsWith(p));

  useEffect(() => {
    if (!needs) { setOpen(false); return; }
    const tick = () => {
      const at = Number(localStorage.getItem(SHOWN_KEY) || 0);
      const wait = at ? EVERY_MS : FIRST_DELAY_MS;
      if (!open && Date.now() - (at || pageLoadedAt) >= wait) {
        localStorage.setItem(SHOWN_KEY, String(Date.now()));
        setOpen(true);
      }
    };
    tick();
    const id = setInterval(tick, 5000);
    return () => clearInterval(id);
  }, [needs, open]);

  if (!needs || !open) return null;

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

  const active = hover ?? picked;
  const close = () => { localStorage.setItem(SHOWN_KEY, String(Date.now())); setOpen(false); };

  return createPortal(
    <div className="fixed inset-0 z-[150] flex items-center justify-center overflow-y-auto bg-black/55 p-3 backdrop-blur-sm sm:p-6" role="dialog" aria-modal="true">
      <section className="theme-pastel ps-card relative my-auto w-full max-w-xl overflow-hidden !rounded-hero !p-0 shadow-2xl">
        {/* Xarita */}
        <div className="relative bg-[linear-gradient(135deg,#0f3d3b,#1b6b5f)] px-4 pb-3 pt-5 sm:px-6">
          <button type="button" aria-label="Keyinroq" onClick={close}
            className="absolute right-3 top-3 z-10 rounded-full bg-white/15 p-1.5 text-white hover:bg-white/25">
            <X className="size-4" />
          </button>
          <div className="mb-2 flex items-center gap-2 pr-10 text-white">
            <span className="inline-flex size-9 items-center justify-center rounded-full bg-white/15"><MapPin className="size-4.5" /></span>
            <div>
              <p className="text-[17px] font-bold leading-tight">Qaysi viloyatdansiz?</p>
              <p className="text-[12px] text-white/70">Xaritadan yoki ro&apos;yxatdan tanlang · +{REGION_REWARD_COINS} tanga</p>
            </div>
          </div>
          <svg viewBox={UZ_MAP_VIEWBOX} className="mx-auto block max-h-[300px] w-full" role="group" aria-label="O'zbekiston xaritasi">
            <defs>
              <filter id="rg-glow" x="-20%" y="-20%" width="140%" height="140%">
                <feDropShadow dx="0" dy="6" stdDeviation="8" floodColor="#000" floodOpacity="0.45" />
              </filter>
            </defs>
            {REGIONS.filter((r) => r !== active).map((r) => (
              <path key={r} d={UZ_MAP_PATHS[r]} onMouseEnter={() => setHover(r)} onMouseLeave={() => setHover(null)} onClick={() => setPicked(r)}
                fill={active ? 'rgba(255,255,255,0.14)' : 'rgba(255,255,255,0.3)'} stroke="rgba(255,255,255,0.75)" strokeWidth="2" strokeLinejoin="round"
                className="cursor-pointer transition-colors hover:fill-white/50" />
            ))}
            {/* Toshkent shahri juda kichik: ko'rinadigan nuqta */}
            {active !== 'Toshkent shahri' && (
              <circle cx={UZ_MAP_CENTERS['Toshkent shahri'][0]} cy={UZ_MAP_CENTERS['Toshkent shahri'][1]} r="9" fill="#ffd166" stroke="#fff" strokeWidth="2.5"
                className="cursor-pointer" onMouseEnter={() => setHover('Toshkent shahri')} onMouseLeave={() => setHover(null)} onClick={() => setPicked('Toshkent shahri')} />
            )}
            {/* Tanlangan viloyat: alohida ajralib, rangli, soyali */}
            {active && (
              <g filter="url(#rg-glow)" onMouseEnter={() => setHover(active)} onMouseLeave={() => setHover(null)} onClick={() => setPicked(active)} className="cursor-pointer">
                <path d={UZ_MAP_PATHS[active]} fill="#ffb02e" stroke="#fff" strokeWidth="4" strokeLinejoin="round" />
                {active === 'Toshkent shahri' && (
                  <circle cx={UZ_MAP_CENTERS[active][0]} cy={UZ_MAP_CENTERS[active][1]} r="14" fill="#ffb02e" stroke="#fff" strokeWidth="4" />
                )}
              </g>
            )}
          </svg>
          <p className="mt-1 h-6 text-center text-[15px] font-bold text-white">{active ?? 'Viloyatni tanlang'}</p>
        </div>

        {/* Ro'yxat */}
        <div className="p-4 sm:p-5">
          <div className="flex flex-wrap gap-2">
            {REGIONS.map((r) => (
              <button key={r} type="button" disabled={busy} onClick={() => setPicked(r)} onMouseEnter={() => setHover(r)} onMouseLeave={() => setHover(null)}
                className={`rounded-full px-3 py-1.5 text-[12.5px] font-bold transition disabled:opacity-50 ${picked === r ? 'bg-[var(--ps-green)] text-white' : 'bg-[var(--ps-neutral)] hover:-translate-y-0.5'}`}>
                {r}
              </button>
            ))}
          </div>
          <button type="button" disabled={!picked || busy} onClick={() => picked && choose(picked)}
            className="ps-btn ps-btn-ink mt-4 w-full justify-center disabled:opacity-50">
            {busy ? 'Saqlanmoqda…' : picked ? `${picked} — tasdiqlash` : 'Viloyatni tanlang'}
          </button>
        </div>
      </section>
    </div>,
    document.body,
  );
}
