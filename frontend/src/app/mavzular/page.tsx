import type { Metadata } from 'next';
import LandingNav from '@/components/landing/LandingNav';
import FilterList from '@/components/landing/FilterList';
import PublicCta from '@/components/landing/PublicCta';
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
    <div className="min-h-screen bg-[#F2F0FA] text-[#17161D] antialiased">
      <LandingNav />
      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
        <h1 className="ps-display font-bold text-[2rem] leading-tight sm:text-[2.75rem]">Mavzular bo&apos;yicha testlar va javoblar</h1>
        <p className="mt-3 text-slate-600">
          Har bir mavzu sahifasida namunaviy test savollari, to&apos;g&apos;ri javoblar va izohlar bor.
          To&apos;liq mashq, xatolar tahlili va ball prognozi — ro&apos;yxatdan o&apos;tgach bepul.
        </p>
        {topics.length === 0 ? (
          <p className="mt-10 text-slate-500">Mavzular hozircha yuklanmadi. Birozdan keyin qayta urinib ko&apos;ring.</p>
        ) : (
          <FilterList search="Mavzu qidirish..."
            groups={Object.entries(bySubject).map(([label, items]) => ({
              label,
              items: items.map((t) => ({ href: `/mavzular/${t.slug}`, title: t.title, count: t.question_count })),
            }))}
          />
        )}
        <PublicCta title="Bugun bitta test — imtihonda grant va kontrakt farqi." note="Ro'yxatdan o'tish bepul." src="seo_mavzular" />
      </main>
    </div>
  );
}
