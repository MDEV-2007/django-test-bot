import type { Metadata } from 'next';
import Link from 'next/link';
import LandingNav from '@/components/landing/LandingNav';
import PublicCta from '@/components/landing/PublicCta';
import { AEO_FAQ_ITEMS, type FaqItem } from '@/lib/faq-data';

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL || 'https://ilmildizi.uz';

export const metadata: Metadata = {
  title: "IlmIldizi haqida savol-javoblar — DTM, Milliy sertifikat, CEFR",
  description:
    "IlmIldizi nima, Rasch modeli bo'yicha baholash qanday ishlaydi, nimalar bepul va nimalar Premium — abituriyentlar eng ko'p beradigan savollarga javoblar.",
  alternates: { canonical: '/faq' },
  robots: { index: true, follow: true },
  openGraph: { type: 'website', locale: 'uz_UZ', url: `${SITE_URL}/faq`, siteName: 'IlmIldizi' },
};

// Platformaning o'zi haqida aniq savollar (faq-data dagi umumiy savollarga qo'shimcha).
const ABOUT: FaqItem[] = [
  {
    q: 'IlmIldizi nima?',
    a: "IlmIldizi (ilmildizi.uz) — DTM (UZBMB) kirish imtihonlari, Milliy sertifikat va CEFR ingliz tili imtihoniga onlayn tayyorlanish platformasi. Unda mock testlar, kunlik qisqa mashqlar, xatolar ustida ishlash va AI ustoz bor. Sayt va Telegram bot (@ilmildiziuz_bot) orqali ishlaydi.",
  },
  {
    q: "Rasch modeli bo'yicha baholash nima va u qanday ishlaydi?",
    a: "Rasch modeli savollarning qiyinligini hisobga oladi: qiyin savolga to'g'ri javob oson savolga qaraganda ko'proq ball beradi. Shuning uchun natija oddiy to'g'ri javoblar sonidan farq qiladi. Milliy sertifikat formatidagi mock testlarda natija shu yondashuvda ko'rsatiladi.",
  },
  {
    q: "Platforma bepulmi?",
    a: "Ro'yxatdan o'tish, mashq testlari, kunlik mashg'ulot va xatolar ustida ishlash bepul. Ayrim imkoniyatlar — masalan, Writing javobini AI bilan batafsil tekshirish va premium mock testlar — Premium obunada.",
  },
  {
    q: 'Xatolarim ustida qanday ishlayman?',
    a: "Testda xato qilgan savollaringiz takrorlash ro'yxatiga tushadi va 1, 3 va 7 kundan keyin qayta chiqadi. Savolga ketma-ket to'g'ri javob bersangiz, u o'zlashtirilgan hisoblanadi; yana xato qilsangiz, boshidan takrorlanadi.",
  },
  {
    q: "Savolda xato topsam nima qilaman?",
    a: "Test natijasi sahifasida har bir savol ostida «Savolda xato bormi?» tugmasi bor. Xabaringiz ko'rib chiqiladi va savol tuzatiladi.",
  },
  {
    q: "Natijam rasmiy sertifikatmi?",
    a: "Yo'q. IlmIldizi'dagi natijalar tayyorgarlik uchun mo'ljallangan taxminiy natijalardir. Rasmiy sertifikat va DTM natijasi faqat rasmiy imtihonda beriladi.",
  },
];

export default function FaqPage() {
  const items = [...ABOUT, ...AEO_FAQ_ITEMS];
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: items.map((f) => ({ '@type': 'Question', name: f.q, acceptedAnswer: { '@type': 'Answer', text: f.a } })),
  };

  return (
    <div className="min-h-screen bg-[#F2F0FA] text-[#17161D] antialiased">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      <LandingNav />
      <main className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
        <h1 className="ps-display text-[2rem] leading-tight sm:text-[2.75rem]">IlmIldizi haqida savol-javoblar</h1>
        <p className="mt-3 text-slate-600">DTM, Milliy sertifikat va CEFR tayyorgarligi bo&apos;yicha eng ko&apos;p beriladigan savollar.</p>
        <div className="mt-6 space-y-2">
          {items.map((f, i) => (
            <details key={f.q} open={i === 0} className="group rounded-3xl bg-white p-5 open:bg-lilac">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-3 font-bold [&::-webkit-details-marker]:hidden">
                {f.q}
                <span aria-hidden className="text-2xl leading-none group-open:rotate-45">+</span>
              </summary>
              <p className="mt-2 text-sm leading-relaxed">{f.a}</p>
            </details>
          ))}
        </div>
        <PublicCta title="Bugun bitta test — imtihonda grant va kontrakt farqi." note="Ro'yxatdan o'tish bepul." src="seo_faq" />
        <p className="mt-10 text-sm text-slate-500">
          Batafsil: <Link href="/dtm-test" className="underline">DTM testlar</Link> ·{' '}
          <Link href="/milliy-sertifikat" className="underline">Milliy sertifikat</Link> ·{' '}
          <Link href="/cefr" className="underline">CEFR mock test</Link> ·{' '}
          <Link href="/fanlar" className="underline">Fanlar bo&apos;yicha testlar</Link> ·{' '}
          <Link href="/testlar" className="underline">Namunaviy testlar</Link> ·{' '}
          <Link href="/mavzular" className="underline">Mavzular bo&apos;yicha testlar</Link>
        </p>
      </main>
    </div>
  );
}
