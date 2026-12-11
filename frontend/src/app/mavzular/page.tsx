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
    <div className="theme-pastel min-h-screen text-foreground antialiased">
      <LandingNav />
      <main className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
        <h1 className="font-heading text-balance text-3xl font-bold sm:text-4xl">Mavzular bo&apos;yicha testlar va javoblar</h1>
        <p className="mt-3 max-w-2xl leading-relaxed text-muted-foreground">
          Har bir mavzu sahifasida namunaviy test savollari, to&apos;g&apos;ri javoblar va izohlar bor.
          To&apos;liq mashq, xatolar tahlili va ball prognozi — ro&apos;yxatdan o&apos;tgach bepul.
        </p>
        {topics.length === 0 ? (
          <p className="mt-10 text-muted-foreground">Mavzular hozircha yuklanmadi. Birozdan keyin qayta urinib ko&apos;ring.</p>
        ) : (
          Object.entries(bySubject).map(([subject, items]) => (
            <section key={subject} className="mt-10">
              <h2 className="text-xl font-semibold">{subject}</h2>
              <ul className="mt-4 grid gap-3 sm:grid-cols-2">
                {items.map((t) => (
                  <li key={t.slug}>
                    <Link
                      href={`/mavzular/${t.slug}`}
                      className="block rounded-card border border-[var(--border-card)] bg-[var(--surface-card)] p-4 text-foreground transition-colors hover:border-[var(--brand-border)] hover:bg-[var(--surface-hover)]"
                    >
                      <span className="font-semibold">{t.title}</span>
                      <span className="mt-1 block text-sm text-muted-foreground">{t.question_count} ta test savoli</span>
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
