import type { Metadata } from 'next';
import Link from 'next/link';
import LandingNav from '@/components/landing/LandingNav';
import PublicCta from '@/components/landing/PublicCta';
import { loadPublicTestSets, SITE_URL } from '@/lib/publicTopics';

// Har so'rovda chiziladi; backend javobi lib/publicTopics da keshlanadi (build paytida backend yo'q).
export const dynamic = 'force-dynamic';

export const metadata: Metadata = {
  title: "Bepul namunaviy testlar — Milliy sertifikat, DTM, CEFR",
  description:
    "Milliy sertifikat, DTM va CEFR formatidagi bepul namunaviy testlar ro'yxati: har bir test sahifasida savollar, to'g'ri javoblar va izohlar.",
  alternates: { canonical: '/testlar' },
  robots: { index: true, follow: true },
  openGraph: { type: 'website', locale: 'uz_UZ', url: `${SITE_URL}/testlar`, siteName: 'IlmIldizi' },
};

export default async function TestSetsIndexPage() {
  const sets = await loadPublicTestSets();
  const bySubject = sets.reduce<Record<string, typeof sets>>((acc, t) => {
    (acc[t.subject || 'Boshqa'] ||= []).push(t);
    return acc;
  }, {});

  return (
    <div className="min-h-screen bg-[#F2F0FA] text-[#17161D] antialiased">
      <LandingNav />
      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
        <h1 className="ps-display text-[2rem] leading-tight sm:text-[2.75rem]">Bepul namunaviy testlar</h1>
        <p className="mt-3 text-slate-600">
          Milliy sertifikat, DTM va CEFR formatidagi testlar. Har bir sahifada namunaviy savollar va javoblar; to&apos;liq
          testni vaqt bilan yechish — ro&apos;yxatdan o&apos;tgach bepul.
        </p>
        {sets.length === 0 ? (
          <p className="mt-10 text-slate-500">Testlar hozircha yuklanmadi. Birozdan keyin qayta urinib ko&apos;ring.</p>
        ) : (
          Object.entries(bySubject).map(([subject, items]) => (
            <section key={subject} className="mt-4 rounded-[28px] bg-white p-4 sm:p-5">
              <h2 className="inline-block rounded-full bg-lilac px-3 py-1 text-xs font-bold">{subject}</h2>
              <ul className="mt-2 divide-y divide-[#ECEAF4]">
                {items.map((t) => (
                  <li key={t.slug}>
                    <Link href={`/testlar/${t.slug}`} className="flex items-center justify-between gap-3 py-3 text-sm">
                      <span className="font-medium">{t.title}</span>
                      <span className="shrink-0 text-xs text-slate-500">{t.question_count} savol</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))
        )}
        <p className="mt-10 text-sm text-slate-500">
          Fanlar bo&apos;yicha: <Link href="/fanlar" className="underline">barcha fanlar</Link> ·{' '}
          <Link href="/faq" className="underline">Savol-javoblar</Link>
        </p>
        <PublicCta title="Bugun bitta test — imtihonda grant va kontrakt farqi." note="Ro'yxatdan o'tish bepul." src="seo_testlar" />
      </main>
    </div>
  );
}
