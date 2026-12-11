import type { Metadata } from 'next';
import Link from 'next/link';
import LandingNav from '@/components/landing/LandingNav';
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
    <div className="theme-pastel min-h-screen text-foreground antialiased">
      <LandingNav />
      <main className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
        <h1 className="font-heading text-balance text-3xl font-bold sm:text-4xl">Bepul namunaviy testlar</h1>
        <p className="mt-3 max-w-2xl leading-relaxed text-muted-foreground">
          Milliy sertifikat, DTM va CEFR formatidagi testlar. Har bir sahifada namunaviy savollar va javoblar; to&apos;liq
          testni vaqt bilan yechish — ro&apos;yxatdan o&apos;tgach bepul.
        </p>
        {sets.length === 0 ? (
          <p className="mt-10 text-muted-foreground">Testlar hozircha yuklanmadi. Birozdan keyin qayta urinib ko&apos;ring.</p>
        ) : (
          Object.entries(bySubject).map(([subject, items]) => (
            <section key={subject} className="mt-10">
              <h2 className="text-xl font-semibold">{subject}</h2>
              <ul className="mt-4 space-y-2">
                {items.map((t) => (
                  <li key={t.slug}>
                    <Link href={`/testlar/${t.slug}`} className="block rounded-card border border-[var(--border-card)] bg-[var(--surface-card)] px-4 py-3 text-foreground transition-colors hover:border-[var(--brand-border)] hover:bg-[var(--surface-hover)]">
                      <span className="font-medium">{t.title}</span>
                      <span className="ml-2 text-sm text-muted-foreground">· {t.question_count} savol</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))
        )}
        <p className="mt-10 text-sm text-muted-foreground">
          Fanlar bo&apos;yicha: <Link href="/fanlar" className="underline">barcha fanlar</Link> ·{' '}
          <Link href="/faq" className="underline">Savol-javoblar</Link>
        </p>
      </main>
    </div>
  );
}
