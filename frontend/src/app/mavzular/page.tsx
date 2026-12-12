import type { Metadata } from 'next';
import Link from 'next/link';
import LandingNav from '@/components/landing/LandingNav';
import { loadPublicTopics, SITE_URL } from '@/lib/publicTopics';

// Har so'rovda chiziladi; backend javobi lib/publicTopics da 1 soat keshlanadi. Build paytida
// backend yo'q — sahifa bo'sh ro'yxat bilan keshlanib qolmasin.
export const dynamic = 'force-dynamic';

export const metadata: Metadata = {
  title: "Mavzular bo'yicha testlar va javoblar — DTM, Milliy sertifikat",
  description:
    "Tarix, matematika, ona tili, biologiya va boshqa fanlar mavzulari bo'yicha test savollari, to'g'ri javoblar va izohlar. DTM va Milliy sertifikatga bepul tayyorgarlik.",
  alternates: { canonical: '/mavzular' },
  robots: { index: true, follow: true },
  openGraph: { type: 'website', locale: 'uz_UZ', url: `${SITE_URL}/mavzular`, siteName: 'IlmIldizi' },
};

export default async function TopicsIndexPage() {
  const topics = await loadPublicTopics();
  const bySubject = topics.reduce<Record<string, typeof topics>>((acc, t) => {
    (acc[t.subject || 'Boshqa'] ||= []).push(t);
    return acc;
  }, {});

  return (
    <div className="min-h-screen bg-[#F2F0FA] text-slate-900 antialiased">
      <LandingNav />
      <main className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
        <h1 className="text-3xl font-bold sm:text-4xl">Mavzular bo&apos;yicha testlar va javoblar</h1>
        <p className="mt-3 text-slate-600">
          Har bir mavzu sahifasida namunaviy test savollari, to&apos;g&apos;ri javoblar va izohlar bor.
          To&apos;liq mashq, xatolar tahlili va ball prognozi — ro&apos;yxatdan o&apos;tgach bepul.
        </p>
        {topics.length === 0 ? (
          <p className="mt-10 text-slate-500">Mavzular hozircha yuklanmadi. Birozdan keyin qayta urinib ko&apos;ring.</p>
        ) : (
          Object.entries(bySubject).map(([subject, items]) => (
            <section key={subject} className="mt-10">
              <h2 className="text-xl font-semibold">{subject}</h2>
              <ul className="mt-4 grid gap-3 sm:grid-cols-2">
                {items.map((t) => (
                  <li key={t.slug}>
                    <Link
                      href={`/mavzular/${t.slug}`}
                      className="block rounded-xl border border-slate-200 bg-white p-4 transition hover:border-emerald-400"
                    >
                      <span className="font-semibold">{t.title}</span>
                      <span className="mt-1 block text-sm text-slate-500">{t.question_count} ta test savoli</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))
        )}
      </main>
    </div>
  );
}
