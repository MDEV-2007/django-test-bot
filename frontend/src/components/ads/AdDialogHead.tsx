import { DialogDescription, DialogTitle } from '@/components/ui/dialog';

/* Reklama ariza oynalarining to'q "premium" sarlavhasi — reklama kartalari bilan bir xil uslub. */
export const AD_DIALOG_CLASS =
  'ps-shell ps-dialog max-h-[92svh] gap-0 overflow-y-auto rounded-[30px] !p-0 sm:max-w-md [&_[data-slot=dialog-close]]:z-10 [&_[data-slot=dialog-close]]:text-white [&_[data-slot=dialog-close]:hover]:!bg-white/15';

export const AD_FIELD_CLASS =
  'h-12 rounded-full !border-0 !bg-[var(--ps-neutral)] px-4 text-sm text-[var(--text-primary)]';

export const AD_CTA_CLASS =
  'flex min-h-13 w-full cursor-pointer items-center justify-center gap-2 rounded-full bg-[linear-gradient(135deg,#FFF0BE,#F7D36B_45%,#DDA224)] px-4 py-2 text-[14px] font-extrabold text-[#16161D] shadow-[0_16px_30px_-16px_rgba(221,162,36,0.95)] transition hover:brightness-105 disabled:opacity-60';

export default function AdDialogHead({
  centerName,
  logo,
  badge,
  title,
  description,
}: {
  centerName: string;
  logo?: string;
  badge?: string;
  title: string;
  description: string;
}) {
  return (
    <div className="relative isolate overflow-hidden bg-[#16161D] p-6 pr-12 text-left text-white">
      <span aria-hidden className="absolute -right-16 -top-20 -z-10 size-56 rounded-full bg-[#F7D36B]/30 blur-3xl" />
      <span aria-hidden className="absolute -bottom-24 -left-16 -z-10 size-56 rounded-full bg-[#6A55D6]/40 blur-3xl" />
      <div className="flex items-center gap-3.5">
        <span className="flex size-14 shrink-0 items-center justify-center overflow-hidden rounded-2xl bg-[#F7D36B] text-lg font-bold text-[#16161D] ring-2 ring-[#F7D36B] ring-offset-2 ring-offset-[#16161D]">
          {logo ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={logo} alt="" className="size-full object-cover" />
          ) : (
            centerName.slice(0, 2)
          )}
        </span>
        <div className="min-w-0">
          <p className="text-[15px] font-bold leading-tight">{centerName}</p>
          {badge && <p className="mt-1 text-[11.5px] font-bold text-[#F7D36B]">{badge}</p>}
        </div>
      </div>
      <DialogTitle className="mt-4 text-[21px] font-bold leading-tight tracking-[-0.03em] text-white">{title}</DialogTitle>
      <DialogDescription className="mt-2 text-[12.5px] leading-relaxed text-white/65">{description}</DialogDescription>
    </div>
  );
}
