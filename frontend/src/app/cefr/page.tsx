import type { Metadata } from 'next';
import Link from 'next/link';
import LandingNav from '@/components/landing/LandingNav';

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
    <div className="theme-pastel min-h-screen text-foreground antialiased">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      <LandingNav />
      <main className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
        <h1 className="font-heading text-balance text-3xl font-bold sm:text-4xl">CEFR mock test online: Listening, Reading, Writing</h1>
        <p className="mt-4 text-lg text-muted-foreground">
          Ingliz tili bo&apos;yicha CEFR imtihoni formatidagi mock testlarni onlayn yeching, xatolaringiz izohini
          o&apos;qing va taxminiy darajangizni bilib oling.
        </p>

        <section className="mt-10">
          <h2 className="text-xl font-semibold">Mock test tarkibi</h2>
          <ul className="mt-4 grid gap-3 sm:grid-cols-3">
            {[
              ['Listening', "Audio yozuvlar asosidagi savollar, vaqt bilan."],
              ['Reading', "Matnlar: bo'sh joyni to'ldirish, True/False/Not Given, moslashtirish."],
              ['Writing', "Yozma topshiriq; AI tekshiruvi Premium'da."],
            ].map(([t, d]) => (
              <li key={t} className="rounded-card border border-[var(--border-card)] bg-[var(--surface-card)] p-4 text-foreground">
                <span className="font-semibold">{t}</span>
                <span className="mt-1 block text-sm text-muted-foreground">{d}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="mt-10">
          <h2 className="text-xl font-semibold">Qanday ishlaydi</h2>
          <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-[var(--text-secondary)]">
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
                <dd className="mt-1 text-[var(--text-secondary)]">{f.a}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section className="mt-12 rounded-card bg-[var(--brand)] p-6 text-[var(--on-brand)]">
          <h2 className="text-xl font-semibold">CEFR mock testni boshlang</h2>
          <p className="mt-2 text-[var(--on-brand)]">Ro&apos;yxatdan o&apos;tish bepul.</p>
          <Link href="/register?src=seo_cefr" className="mt-4 inline-block rounded-tile bg-[var(--ps-on-ink)] px-5 py-2.5 font-semibold text-[var(--ps-ink-solid)]">
            Bepul boshlash
          </Link>
        </section>

        <p className="mt-8 text-sm text-muted-foreground">
          Boshqa imtihonlar: <Link href="/milliy-sertifikat" className="underline">Milliy sertifikat</Link> ·{' '}
          <Link href="/dtm-test" className="underline">DTM testlar</Link> · <Link href="/faq" className="underline">Savol-javoblar</Link>
        </p>
      </main>
    </div>
  );
}
