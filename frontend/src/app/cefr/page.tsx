import type { Metadata } from 'next';
import Link from 'next/link';
import LandingNav from '@/components/landing/LandingNav';
import PublicCta from '@/components/landing/PublicCta';

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL || 'https://ilmildizi.uz';

export const metadata: Metadata = {
  title: 'CEFR mock test online — Reading, Listening, Writing',
  description:
    "CEFR ingliz tili imtihoni formatidagi onlayn mock testlar: Listening, Reading va Writing. Natijangiz va taxminiy darajangizni (B1, B2, C1) bilib oling.",
  keywords: [
    'cefr test online', 'cefr mock test', 'cefr uzbekistan', 'cefr mock test online bepul',
    'b2 daraja test', 'cefr english practice', 'cefr reading listening', 'cefr writing tekshirish',
  ],
  alternates: { canonical: '/cefr' },
  robots: { index: true, follow: true },
  openGraph: {
    type: 'website', locale: 'uz_UZ', url: `${SITE_URL}/cefr`, siteName: 'IlmIldizi',
    title: 'CEFR mock test online — IlmIldizi',
    description: "Listening, Reading va Writing bo'limlari bilan CEFR formatidagi onlayn mock testlar.",
  },
};

const FAQ = [
  {
    q: "CEFR imtihoniga onlayn qanday tayyorlansa bo'ladi?",
    a: "Real imtihon formatidagi mock testlarni vaqt bilan yeching, har bir xatoning izohini o'qing va zaif bo'limni (Listening, Reading yoki Writing) alohida mashq qiling. IlmIldizi'da mock testlar shu formatda, natija esa bo'limlar kesimida ko'rsatiladi.",
  },
  {
    q: "IlmIldizi'dagi CEFR mock testda qaysi bo'limlar bor?",
    a: "Listening (audio bilan), Reading (matn va savollar: bo'sh joyni to'ldirish, True/False/Not Given va boshqalar) hamda Writing (yozma topshiriq). Speaking bo'limi hozircha yo'q.",
  },
  {
    q: "Writing qismi qanday tekshiriladi?",
    a: "Writing javobini yozish bepul. Uni mezonlar bo'yicha AI tekshiruvi — ball, taxminiy daraja va xatolar ro'yxati — Premium obunada mavjud.",
  },
  {
    q: "Natijada nima ko'rsatiladi?",
    a: "To'g'ri javoblar soni, bo'limlar bo'yicha natija va taxminiy CEFR darajasi. Bu mashq natijasi; rasmiy sertifikat faqat rasmiy imtihon markazida beriladi.",
  },
];

export default function CefrPage() {
  const jsonLd = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'BreadcrumbList',
        itemListElement: [
          { '@type': 'ListItem', position: 1, name: 'Bosh sahifa', item: SITE_URL },
          { '@type': 'ListItem', position: 2, name: 'CEFR mock test', item: `${SITE_URL}/cefr` },
        ],
      },
      {
        '@type': 'FAQPage',
        mainEntity: FAQ.map((f) => ({ '@type': 'Question', name: f.q, acceptedAnswer: { '@type': 'Answer', text: f.a } })),
      },
    ],
  };

  return (
    <div className="min-h-screen bg-[#F2F0FA] text-[#17161D] antialiased">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      <LandingNav />
      <main className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
        <section className="rounded-[32px] bg-[#FCE7A8] p-6 sm:p-8">
          <span className="inline-block rounded-full bg-[#17161D] px-3 py-1 text-xs font-bold text-white">CEFR Multi-Level</span>
          <h1 className="ps-display font-bold mt-4 text-[2rem] leading-tight sm:text-[2.75rem]">CEFR mock test online: Listening, Reading, Writing</h1>
          <p className="mt-3 text-sm leading-relaxed">
            Ingliz tili bo&apos;yicha CEFR imtihoni formatidagi mock testlarni onlayn yeching, xatolaringiz izohini
            o&apos;qing va taxminiy darajangizni bilib oling.
          </p>
          <Link href="/register?src=seo_cefr" className="mt-5 block rounded-full bg-[#17161D] px-5 py-4 text-center text-sm font-bold text-white sm:max-w-xs">
            CEFR mockni boshlash
          </Link>
        </section>

        <section className="mt-10">
          <h2 className="text-xl font-semibold">Mock test tarkibi</h2>
          <ul className="mt-4 grid gap-3 sm:grid-cols-3">
            {[
              ['Listening', "Audio yozuvlar asosidagi savollar, vaqt bilan."],
              ['Reading', "Matnlar: bo'sh joyni to'ldirish, True/False/Not Given, moslashtirish."],
              ['Writing', "Yozma topshiriq; AI tekshiruvi Premium'da."],
            ].map(([t, d], i) => (
              <li key={t} className={`rounded-3xl p-4 ${['bg-[#DBD5FB]', 'bg-[#CFEFE0]', 'bg-[#FCE7A8]'][i]}`}>
                <span className="font-semibold">{t}</span>
                <span className="mt-1 block text-sm text-slate-600">{d}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="mt-10">
          <h2 className="text-xl font-semibold">Qanday ishlaydi</h2>
          <ol className="mt-3 list-decimal space-y-2 rounded-3xl bg-white p-5 pl-10 text-sm font-medium">
            <li>Ro&apos;yxatdan o&apos;ting (sayt yoki Telegram bot orqali).</li>
            <li>Testlar bo&apos;limida ingliz tili / CEFR mock testini tanlang.</li>
            <li>Testni vaqt bilan yeching — natija va xatolar tahlili darhol chiqadi.</li>
            <li>Xato qilgan savollaringiz takrorlash ro&apos;yxatiga tushadi va keyingi kunlarda qayta chiqadi.</li>
          </ol>
        </section>

        <section className="mt-10">
          <h2 className="text-xl font-semibold">Ko&apos;p beriladigan savollar</h2>
          <dl className="mt-4 space-y-5">
            {FAQ.map((f) => (
              <div key={f.q}>
                <dt className="font-semibold">{f.q}</dt>
                <dd className="mt-1 text-slate-700">{f.a}</dd>
              </div>
            ))}
          </dl>
        </section>

        <PublicCta title="CEFR mock testni boshlang" note="Ro'yxatdan o'tish bepul." src="seo_cefr" />

        <p className="mt-8 text-sm text-slate-500">
          Boshqa imtihonlar: <Link href="/milliy-sertifikat" className="underline">Milliy sertifikat</Link> ·{' '}
          <Link href="/dtm-test" className="underline">DTM testlar</Link> · <Link href="/faq" className="underline">Savol-javoblar</Link>
        </p>
      </main>
    </div>
  );
}
