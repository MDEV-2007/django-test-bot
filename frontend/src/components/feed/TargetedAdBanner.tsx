'use client';

import React, { useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { PhoneCall, Sparkles, Building2, CheckCircle2, ChevronRight, X, Coins, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { tgHaptic } from '@/lib/telegram';
import { apiFetch } from '@/lib/api-client';
import { toast } from 'sonner';
import { cn } from '@/lib/utils';
import { useAuthStore } from '@/lib/auth-store';
import { trackAd, useAdImpression } from '@/lib/adTracking';

export type TargetedOfferData = {
  id: number;
  center_id: number;
  center_name: string;
  center_logo?: string;
  center_phone?: string;
  title: string;
  description: string;
  cta_text: string;
  badge_text: string;
  banner_url?: string;
  video_url?: string;
  subject?: string;
  is_sponsored?: boolean;
  sponsored_label?: string;
};

interface TargetedAdBannerProps {
  offer: TargetedOfferData;
  weakTopics?: string;
  onSuccess?: () => void;
  className?: string;
}

export default function TargetedAdBanner({
  offer,
  weakTopics = '',
  onSuccess,
  className,
}: TargetedAdBannerProps) {
  const { user } = useAuthStore();
  const [modalOpen, setModalOpen] = useState(false);
  const [name, setName] = useState(user?.first_name || user?.username || '');
  const [phone, setPhone] = useState('+998 ');
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [guardianConfirmed, setGuardianConfirmed] = useState(false);
  const bannerRef = useRef<HTMLDivElement>(null);
  useAdImpression(bannerRef, offer.id);

  function handleOpenModal() {
    tgHaptic('medium');
    trackAd(offer.id, 'click');
    setModalOpen(true);
  }

  async function handleSubmitLead() {
    if (!phone || phone.trim().length < 9) {
      toast.error("Iltimos, telefon raqamingizni to'liq kiriting!");
      return;
    }
    if (!guardianConfirmed) {
      toast.error("18 yoshdan kattaligingizni yoki ota-onangiz roziligi borligini tasdiqlang.");
      return;
    }
    setSubmitting(true);
    tgHaptic('medium');

    try {
      const res = await apiFetch<{ success: boolean; message: string }>(
        '/api/v1/system/ads/lead-submit/',
        {
          method: 'POST',
          body: JSON.stringify({
            campaign_id: offer.id,
            name: name.trim(),
            phone: phone.trim(),
            // Tasdiqlash tugmasi — ma'lumotni markazga yuborishga aniq rozilik.
            // Zaif mavzu va ball serverda haqiqiy natijalardan olinadi.
            consent: true,
            guardian_confirmed: guardianConfirmed,
          }),
        }
      );

      setSubmitted(true);
      toast.success(res.message);
      if (onSuccess) onSuccess();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Arizani yuborishda xatolik");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      {/* Native Ad Banner — "Reklama" deb aniq belgilangan; oltin fon — ko'zga tashlanadi */}
      <div
        ref={bannerRef}
        className={cn(
          'relative w-full rounded-[30px] bg-[linear-gradient(150deg,#F7D36B_0%,rgba(247,211,107,0.18)_32%,rgba(255,255,255,0.08)_68%,#D69A1E_100%)] p-[1.5px] text-white shadow-[0_28px_50px_-28px_rgba(22,22,29,0.85)]',
          className
        )}
      >
        <div className="relative isolate overflow-hidden rounded-[28.5px] bg-[#16161D] p-5 sm:p-6">
          <span aria-hidden className="ps-gold-shine pointer-events-none absolute inset-0 -z-10 opacity-15" />
          <span aria-hidden className="pointer-events-none absolute -right-20 -top-24 -z-10 size-64 rounded-full bg-[#F7D36B]/30 blur-3xl" />
          <span aria-hidden className="pointer-events-none absolute -bottom-24 -left-20 -z-10 size-64 rounded-full bg-[#6A55D6]/40 blur-3xl" />

          {/* Yuqori belgilar */}
          <div className="flex items-center justify-between gap-2">
            <span className="rounded-full border border-[#F7D36B]/40 bg-[#F7D36B]/10 px-2.5 py-1 text-[10px] font-bold uppercase tracking-[0.14em] text-[#F7D36B]">
              {offer.sponsored_label || 'Reklama'}
            </span>
            <span className="flex items-center gap-1 text-[11px] font-semibold text-white/55">
              <ShieldCheck className="size-3.5" />
              Homiy kontent
            </span>
          </div>

          {/* Markaz */}
          <div className="mt-4 flex items-center gap-3.5">
            <span className="flex size-14 shrink-0 items-center justify-center overflow-hidden rounded-2xl bg-[#F7D36B] text-[#16161D] ring-2 ring-[#F7D36B] ring-offset-2 ring-offset-[#16161D]">
              {offer.center_logo ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={offer.center_logo} alt="" className="size-full object-cover" />
              ) : (
                <Building2 className="size-6" />
              )}
            </span>
            <span className="min-w-0 text-[15px] font-bold leading-tight">{offer.center_name}</span>
          </div>

          <h3 className="mt-4 text-[22px] font-bold leading-tight tracking-[-0.03em] sm:text-[26px] [font-family:var(--font-grotesk),var(--font-sans),sans-serif]">
            {offer.title}
          </h3>
          <p className="mt-2 max-w-2xl text-[13px] leading-relaxed text-white/65">{offer.description}</p>
          {offer.badge_text && (
            <span className="mt-3 inline-flex items-center gap-1.5 rounded-2xl bg-white/8 px-3 py-1.5 text-[11.5px] font-bold text-[#F7D36B] ring-1 ring-inset ring-white/10">
              <Sparkles className="size-3.5 shrink-0" />
              {offer.badge_text}
            </span>
          )}

          <button
            type="button"
            onClick={handleOpenModal}
            className="group mt-4 flex min-h-13 w-full cursor-pointer items-center justify-between gap-3 rounded-full bg-[linear-gradient(135deg,#FFF0BE,#F7D36B_45%,#DDA224)] py-1.5 pl-5 pr-1.5 text-[13.5px] font-extrabold text-[#16161D] shadow-[0_16px_30px_-16px_rgba(247,211,107,0.9)] transition-transform hover:-translate-y-0.5 active:scale-[0.98]"
          >
            <span className="flex min-w-0 items-center gap-2 text-left">
              <PhoneCall className="size-4 shrink-0" />
              <span>{(offer.cta_text || "1-bosishda ro'yxatdan o'tish (1-dars BEPUL)").replace(/^[📞\s]+/, '').trim()}</span>
            </span>
            <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-[#16161D] text-[#F7D36B] transition-transform group-hover:-rotate-45">
              <ChevronRight className="size-4" />
            </span>
          </button>
        </div>
      </div>

      {/* 1-Click Lead Modal */}
      <AnimatePresence>
        {modalOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-xl p-4">
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="relative w-full max-w-md rounded-3xl bg-zinc-900 border border-white/15 p-5 sm:p-6 shadow-2xl overflow-hidden"
            >
              <button
                onClick={() => setModalOpen(false)}
                className="absolute top-4 right-4 p-2 rounded-full bg-white/10 hover:bg-white/20 text-zinc-400 hover:text-white"
              >
                <X className="size-4" />
              </button>

              {!submitted ? (
                <>
                  <div className="flex items-center gap-3 mb-4">
                    <div className="size-12 rounded-2xl bg-amber-500/20 border border-amber-500/30 flex items-center justify-center text-amber-400 shrink-0">
                      <Building2 className="size-6" />
                    </div>
                    <div>
                      <h4 className="text-base font-bold text-white">{offer.center_name}</h4>
                      <Badge className="bg-emerald-500/20 text-emerald-400 border-emerald-500/30 text-[12px]">
                        1-dars BEPUL • Rasmiy Hamkor
                      </Badge>
                    </div>
                  </div>

                  <h3 className="text-lg font-bold text-white mb-2 leading-tight">
                    {offer.title}
                  </h3>
                  <p className="text-xs text-zinc-300 mb-5 leading-relaxed">
                    Tasdiqlasangiz, ismingiz, telefon raqamingiz va zaif mavzuingiz shu o&apos;quv markazga yuboriladi va markaz siz bilan bog&apos;lanadi. Ma&apos;lumotlar faqat sizning roziligingiz bilan uzatiladi.
                  </p>

                  <div className="space-y-3.5 mb-6">
                    <div>
                      <label className="text-xs font-semibold text-zinc-300 block mb-1">
                        Ismingiz:
                      </label>
                      <Input
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="Ismingizni kiriting"
                        className="bg-zinc-800/80 border-white/10 text-white rounded-xl h-11"
                      />
                    </div>

                    <div>
                      <label className="mb-3 flex items-start gap-2 text-xs text-zinc-300 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={guardianConfirmed}
                          onChange={(e) => setGuardianConfirmed(e.target.checked)}
                          className="mt-0.5 size-4 accent-amber-500"
                        />
                        <span>Men 18 yoshdan kattaman yoki ota-onam (vasiyim) roziligi bor.</span>
                      </label>
                      <label className="text-xs font-semibold text-zinc-300 block mb-1">
                        Telefon raqamingiz:
                      </label>
                      <Input
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        placeholder="+998 90 123 45 67"
                        type="tel"
                        className="bg-zinc-800/80 border-white/10 text-white font-mono rounded-xl h-11"
                      />
                    </div>
                  </div>

                  <div className="p-3 rounded-2xl bg-amber-500/10 border border-amber-500/20 flex items-center gap-2 mb-5 text-amber-300 text-xs">
                    <Coins className="size-4 shrink-0 text-amber-400" />
                    <span>Ro'yxatdan o'tganingiz uchun sizga darhol <b>+20 🪙 Ilm Tanga</b> sovg'a qilinadi!</span>
                  </div>

                  <Button
                    onClick={handleSubmitLead}
                    disabled={submitting}
                    className="w-full h-12 bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-600 hover:to-orange-600 text-black font-bold rounded-2xl text-sm transition-transform active:scale-95"
                  >
                    {submitting ? "Yuborilmoqda..." : "📞 1-bosishda ariza topshirish"}
                  </Button>
                </>
              ) : (
                <div className="text-center py-6 space-y-4">
                  <div className="size-16 rounded-full bg-emerald-500/20 border border-emerald-500/30 flex items-center justify-center text-emerald-400 mx-auto">
                    <CheckCircle2 className="size-8" />
                  </div>
                  <h3 className="text-xl font-bold text-white">
                    Arizangiz qabul qilindi! 🎉
                  </h3>
                  <p className="text-sm text-zinc-300 max-w-sm mx-auto">
                    <b>{offer.center_name}</b> mutaxassisi tez orada siz bilan bog'lanib, bepul dars va chegirmangizni taqdim etadi. Hisobingizga <b>+20 🪙 Ilm Tanga</b> qo'shildi!
                  </p>
                  <Button
                    onClick={() => setModalOpen(false)}
                    className="w-full bg-zinc-800 hover:bg-zinc-700 text-white font-bold rounded-2xl h-11 mt-4"
                  >
                    Tushundim
                  </Button>
                </div>
              )}
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
