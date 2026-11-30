import type { Metadata } from 'next';
import Link from 'next/link';
import LandingNav from '@/components/landing/LandingNav';
import { loadPublicSubjects, SITE_URL } from '@/lib/publicTopics';

// Har so'rovda chiziladi; backend javobi lib/publicTopics da keshlanadi (build paytida backend yo'q).
export const dynamic = 'force-dynamic';

export const metadata: Metadata = {
  title: 'Fanlar bo\'yicha onlayn testlar — DTM, Milliy sertifikat, CEFR',
  description:
    "Matematika, ona tili, tarix, biologiya, ingliz tili va boshqa fanlardan DTM va Milliy sertifikat formatidagi onlayn testlar: savollar, to'g'ri javoblar va izohlar.",
  alternates: { canonical: '/fanlar' },
  robots: { index: true, follow: true },
  openGraph: { type: 'website', locale: 'uz_UZ', url: `${SITE_URL}/fanlar`, siteName: 'IlmIldizi' },
};

export default async function SubjectsIndexPage() {
  const subjects = await loadPublicSubjects();
  return (
    <div className="min-h-screen bg-[#f8fafc] text-slate-900 antialiased">
      <LandingNav />
      <main className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
        <h1 className="text-3xl font-bold sm:text-4xl">Fanlar bo&apos;yicha onlayn testlar</h1>
        <p className="mt-3 text-slate-600">
          DTM, Milliy sertifikat va CEFR formatidagi testlar. Har bir fan sahifasida namunaviy savollar, to&apos;g&apos;ri
          javoblar va izohlar bor.
        </p>
        {subjects.length === 0 ? (
          <p className="mt-10 text-slate-500">Fanlar hozircha yuklanmadi. Birozdan keyin qayta urinib ko&apos;ring.</p>
        ) : (
          <ul className="mt-8 grid gap-3 sm:grid-cols-2">
            {subjects.map((s) => (
              <li key={s.slug}>
                <Link href={`/fanlar/${s.slug}`} className="block rounded-xl border border-slate-200 bg-white p-5 transition hover:border-emerald-400">
                  <span className="text-lg font-semibold">{s.name} testlari</span>
                  <span className="mt-1 block text-sm text-slate-500">{s.question_count} ta ochiq mashq savoli</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-10 text-sm text-slate-500">
          Imtihonlar: <Link href="/dtm-test" className="underline">DTM</Link> ·{' '}
          <Link href="/milliy-sertifikat" className="underline">Milliy sertifikat</Link> ·{' '}
          <Link href="/cefr" className="underline">CEFR</Link> · <Link href="/faq" className="underline">Savol-javoblar</Link>
        </p>
      </main>
    </div>
  );
}
