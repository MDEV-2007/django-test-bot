'use client';

import type { LucideIcon } from 'lucide-react';
import PremiumIcon, { type PremiumIconTone } from '@/components/ui/premium-icon';
import { cn } from '@/lib/utils';

/* iOS 18 Large Title & Smart Stack Header Widget */
export default function PageHero({
  eyebrow,
  eyebrowIcon: EyebrowIcon,
  title,
  description,
  actions,
  tone = 'accent',
  className,
}: {
  eyebrow?: string;
  eyebrowIcon?: LucideIcon;
  title: string;
  description?: string;
  actions?: React.ReactNode;
  tone?: 'accent' | 'amber' | 'rose' | 'indigo' | 'sky' | 'emerald';
  className?: string;
}) {
  const TONE: Record<
    string,
    { iconBg: string; badgeBg: string; badgeText: string; aura: string }
  > = {
    accent: {
      iconBg: 'bg-[#6A55D6]',
      badgeBg: 'bg-[#6A55D6]/10 border-[#6A55D6]/20',
      badgeText: 'text-[#6A55D6]',
      aura: 'bg-[#6A55D6]/[0.08]',
    },
    sky: {
      iconBg: 'bg-[#6A55D6]',
      badgeBg: 'bg-[#6A55D6]/10 border-[#6A55D6]/20',
      badgeText: 'text-[#6A55D6]',
      aura: 'bg-[#6A55D6]/[0.08]',
    },
    amber: {
      iconBg: 'bg-[#E0A81B]',
      badgeBg: 'bg-[#E0A81B]/12 border-[#E0A81B]/25',
      badgeText: 'text-[#E0A81B]',
      aura: 'bg-[#E0A81B]/[0.08]',
    },
    rose: {
      iconBg: 'bg-[#E8664A]',
      badgeBg: 'bg-[#E8664A]/10 border-[#E8664A]/20',
      badgeText: 'text-[#E8664A]',
      aura: 'bg-[#E8664A]/[0.08]',
    },
    indigo: {
      iconBg: 'bg-[#4B3BB0]',
      badgeBg: 'bg-[#4B3BB0]/10 border-[#4B3BB0]/20',
      badgeText: 'text-[#4B3BB0]',
      aura: 'bg-[#4B3BB0]/[0.08]',
    },
    emerald: {
      iconBg: 'bg-[#0F9D7E]',
      badgeBg: 'bg-[#0F9D7E]/10 border-[#0F9D7E]/20',
      badgeText: 'text-[#0F9D7E]',
      aura: 'bg-[#0F9D7E]/[0.08]',
    },
  };
  const t = TONE[tone] ?? TONE.accent;

  return (
    <div
      className={cn(
        'ios-card relative overflow-hidden rounded-2xl p-6 sm:p-7',
        className
      )}
    >
      <div
        className={cn(
          'pointer-events-none absolute -right-20 -top-24 size-72 rounded-full blur-[70px]',
          t.aura
        )}
      />
      <div className="relative flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0 space-y-2">
          {eyebrow && (
            <div className="inline-flex items-center gap-2">
              {EyebrowIcon && (
                <PremiumIcon
                  icon={EyebrowIcon}
                  tone={(tone === 'accent' ? 'sky' : tone) as PremiumIconTone}
                  size="xs"
                  solid
                />
              )}
              <span
                className={cn(
                  'rounded-full border px-2.5 py-0.5 text-[12px] font-bold uppercase tracking-wider',
                  t.badgeBg,
                  t.badgeText
                )}
              >
                {eyebrow}
              </span>
            </div>
          )}
          <h1 className="text-[24px] sm:text-[30px] font-bold tracking-[-0.03em] text-foreground leading-tight">
            {title}
          </h1>
          {description && (
            <p className="max-w-2xl text-[14px] leading-relaxed text-[#6A6878]">
              {description}
            </p>
          )}
        </div>
        {actions && (
          <div className="flex shrink-0 flex-wrap items-center gap-2.5">
            {actions}
          </div>
        )}
      </div>
    </div>
  );
}
