import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import LandingNav from '@/components/landing/LandingNav';
import { loadPublicSubject, loadPublicTestSets, plainText, SITE_URL } from '@/lib/publicTopics';

// Har so'rovda chiziladi; backend javobi lib/publicTopics da keshlanadi (build paytida backend yo'q).
export const dynamic = 'force-dynamic';

type Props = { params: Promise<{ slug: string }> };

/** Fan nomi bilan quriladigan, platformada haqiqatda bor narsalarga tayangan savol-javoblar. */
function subjectFaq(name: string, count: number) {
  return [
    {
      q: `${name} fanidan DTM va Milliy sertifikat testlarini onlayn qayerda yechish mumkin?`,
      a: `IlmIldizi (ilmildizi.uz) da ${name} fanidan ${count} ta ochiq mashq savoli bor. Ro'yxatdan o'tib, testlarni vaqt bilan yechasiz, natija va har bir xatoning tahlilini darhol ko'rasiz.`,
    },
    {
      q: `${name} testlarida xato qilgan savollarim bilan nima bo'ladi?`,
      a: "Xato qilingan savollar takrorlash ro'yxatiga tushadi va 1, 3 va 7 kundan keyin qayta chiqadi — shunday qilib mavzu mustahkamlanadi.",
    },
    {
      q: `${name} testlari bepulmi?`,
      a: "Ro'yxatdan o'tish va mashq testlari bepul. Ayrim mock testlar va qo'shimcha AI tahlil Premium obunada.",
    },
  ];
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const subject = await loadPublicSubject(slug);
  if (!subject) return { title: 'Fan topilmadi', robots: { index: false } };
  const title = `${subject.name} testlari onlayn — DTM va Milliy sertifikat (javoblari bilan)`;
  const description = `${subject.name} fanidan DTM va Milliy sertifikat formatidagi ${subject.question_count} ta onlayn test savoli, to'g'ri javoblar va izohlar. Bepul mashq qiling.`;
  return {
    title,
    description,
    keywords: [
      `${subject.name.toLowerCase()} testlar`, `${subject.name.toLowerCase()} dtm testlari`,
      `${subject.name.toLowerCase()} milliy sertifikat`, `${subject.name.toLowerCase()} test javoblari bilan`,
    ],
    alternates: { canonical: `/fanlar/${subject.slug}` },
    robots: { index: true, follow: true },
    openGraph: { type: 'website', locale: 'uz_UZ', url: `${SITE_URL}/fanlar/${subject.slug}`, siteName: 'IlmIldizi', title, description },
  };
}

export default async function SubjectPage({ params }: Props) {
  const { slug } = await params;
  const subject = await loadPublicSubject(slug);
  if (!subject) notFound();
  const faq = subjectFaq(subject.name, subject.question_count);
  const testSets = (await loadPublicTestSets()).filter((t) => t.subject_slug === subject.slug);

  const jsonLd = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'BreadcrumbList',
        itemListElement: [
          { '@type': 'ListItem', position: 1, name: 'Bosh sahifa', item: SITE_URL },
          { '@type': 'ListItem', position: 2, name: 'Fanlar', item: `${SITE_URL}/fanlar` },
          { '@type': 'ListItem', position: 3, name: subject.name, item: `${SITE_URL}/fanlar/${subject.slug}` },
        ],
      },
      {
        '@type': 'FAQPage',
        mainEntity: [
          ...faq.map((f) => ({ '@type': 'Question', name: f.q, acceptedAnswer: { '@type': 'Answer', text: f.a } })),
          ...subject.questions.map((q) => ({
            '@type': 'Question',
            name: plainText(q.body, 500),
            acceptedAnswer: { '@type': 'Answer', text: [q.correct, plainText(q.explanation, 600)].filter(Boolean).join('. ') },
          })),
        ],
      },
    ],
  };

  return (
    <div className="min-h-screen bg-[#f8fafc] text-slate-900 antialiased">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }} />
      <LandingNav />
      <main className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
        <nav className="text-sm text-slate-500">
          <Link href="/fanlar" className="hover:underline">Fanlar</Link> · {subject.name}
        </nav>
        <h1 className="mt-2 text-3xl font-bold sm:text-4xl">{subject.name} testlari onlayn: DTM va Milliy sertifikat</h1>
        <p className="mt-3 text-slate-600">
          {subject.name} fanidan {subject.question_count} ta ochiq mashq savoli. Quyida namunaviy savollar, to&apos;g&apos;ri
          javoblar va izohlar.
        </p>

        {testSets.length > 0 && (
          <section className="mt-8">
            <h2 className="text-xl font-semibold">{subject.name} bo&apos;yicha namunaviy testlar</h2>
            <ul className="mt-3 space-y-2">
              {testSets.map((t) => (
                <li key={t.slug}>
                  <Link href={`/testlar/${t.slug}`} className="block rounded-lg border border-slate-200 bg-white px-4 py-3 hover:border-emerald-400">
                    {t.title} <span className="text-sm text-slate-500">· {t.question_count} savol</span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        )}

        {subject.topics.length > 0 && (
          <section className="mt-8">
            <h2 className="text-xl font-semibold">Mavzular</h2>
            <ul className="mt-3 grid gap-2 sm:grid-cols-2">
              {subject.topics.map((t) => (
                <li key={t.slug}>
                  <Link href={`/mavzular/${t.slug}`} className="block rounded-lg border border-slate-200 bg-white px-4 py-3 hover:border-emerald-400">
                    {t.title} <span className="text-sm text-slate-500">· {t.question_count} savol</span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        )}

        <section className="mt-10">
          <h2 className="text-xl font-semibold">Namunaviy test savollari</h2>
          <ol className="mt-4 space-y-5">
            {subject.questions.map((q, i) => (
              <li key={q.id} className="rounded-xl border border-slate-200 bg-white p-5">
                <div className="flex gap-2 font-medium">
                  <span>{i + 1}.</span>
                  <div className="[&_p]:m-0" dangerouslySetInnerHTML={{ __html: q.body }} />
                </div>
                <ul className="mt-3 space-y-1 text-sm text-slate-700">
                  {q.options.map((o) => (
                    <li key={o} className={o === q.correct ? 'font-semibold text-emerald-700' : ''}>
                      {o === q.correct ? '✓ ' : '• '}{o}
                    </li>
                  ))}
                </ul>
                {q.explanation && (
                  <div className="mt-3 rounded-lg bg-slate-50 p-3 text-sm text-slate-600 [&_p]:m-0" dangerouslySetInnerHTML={{ __html: q.explanation }} />
                )}
              </li>
            ))}
          </ol>
        </section>

        <section className="mt-10">
          <h2 className="text-xl font-semibold">Ko&apos;p beriladigan savollar</h2>
          <dl className="mt-4 space-y-4">
            {faq.map((f) => (
              <div key={f.q}>
                <dt className="font-semibold">{f.q}</dt>
                <dd className="mt-1 text-slate-700">{f.a}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section className="mt-12 rounded-2xl bg-emerald-600 p-6 text-white">
          <h2 className="text-xl font-semibold">{subject.name} testlarini yeching</h2>
          <p className="mt-2 text-emerald-50">Xatolar tahlili, takrorlash rejasi va ball prognozi. Ro&apos;yxatdan o&apos;tish bepul.</p>
          <Link href={`/register?src=seo_fan_${subject.slug}`} className="mt-4 inline-block rounded-full bg-white px-5 py-2.5 font-semibold text-emerald-700">
            Bepul boshlash
          </Link>
        </section>
      </main>
    </div>
  );
}
