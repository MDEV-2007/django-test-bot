import Image from 'next/image';
import { BrandMark } from '@/components/BrandMark';

/* Maketdagi 38-ekran. Faqat o'rnatilgan ilovada (PWA) ko'rinadi va CSS bilan o'zi yo'qoladi:
   oddiy brauzerda sahifa ochilishini sekinlashtirmaydi. */
export default function Splash() {
  return (
    <div aria-hidden className="ilm-splash fixed inset-0 z-[100] flex-col items-center justify-center gap-5 bg-[#DBD5FB] text-[#17161D]">
      <span className="flex size-44 items-end justify-center overflow-hidden rounded-full bg-white ring-[14px] ring-white/40">
        <Image src="/images/ildizbek/happy.webp" alt="" width={150} height={150} priority />
      </span>
      <span className="flex items-center gap-2.5 text-2xl font-bold" data-no-translit>
        <BrandMark size={44} rounded="rounded-full" />
        <span>Ilm<span className="text-[#0F9D7E]">Ildizi</span></span>
      </span>
      <span className="text-sm font-semibold">Bilim ildizdan o&apos;sadi</span>
    </div>
  );
}
