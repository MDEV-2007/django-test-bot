import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound, permanentRedirect } from 'next/navigation';
import LandingNav from '@/components/landing/LandingNav';
import { loadPublicTestSet, plainText, SITE_URL } from '@/lib/publicTopics';
import SafeHtml from '@/components/SafeHtml';

// Har so'rovda chiziladi; backend javobi lib/publicTopics da keshlanadi (build paytida backend yo'q).
export const dynamic = 'force-dynamic';

type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const ts = await loadPublicTestSet(slug);
  if (!ts) return { title: 'Test topilmadi', robots: { index: false } };
  const title = `${ts.title} — savollar va javoblar`;
  const description = ts.description
    ? plainText(ts.description, 155)
    : `${ts.title}: ${ts.question_count} ta savol, namunaviy savollar to'g'ri javoblari va izohlari bilan. Testni onlayn bepul yeching.`;
  return {
    title,
    description,
    alternates: { canonical: `/testlar/${ts.slug}` },
    robots: { index: true, follow: true },
    openGraph: { type: 'article', locale: 'uz_UZ', url: `${SITE_URL}/testlar/${ts.slug}`, siteName: 'IlmIldizi', title, description },
  };
}

export default async function TestSetPage({ params }: Props) {
  const { slug } = await params;
  const ts = await loadPublicTestSet(slug);
  if (!ts) notFound();
  // Nom o'zgargan yoki faqat id bilan kelingan bo'lsa — bitta canonical manzil.
  if (decodeURIComponent(slug) !== ts.slug) permanentRedirect(`/testlar/${ts.slug}`);

  const jsonLd = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'BreadcrumbList',
        itemListElement: [
          { '@type': 'ListItem', position: 1, name: 'Bosh sahifa', item: SITE_URL },
          { '@type': 'ListItem', position: 2, name: 'Testlar', item: `${SITE_URL}/testlar` },
          { '@type': 'ListItem', position: 3, name: ts.title, item: `${SITE_URL}/testlar/${ts.slug}` },
        ],
      },
      {
        '@type': 'FAQPage',
        mainEntity: ts.questions.map((q) => ({
          '@type': 'Question',
          name: plainText(q.body, 500),
          acceptedAnswer: { '@type': 'Answer', text: [q.correct, plainText(q.explanation, 600)].filter(Boolean).join('. ') },
        })),
      },
    ],
  };

  return (
    <div className="theme-pastel min-h-screen text-foreground antialiased">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }} />
      <LandingNav />
      <main className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
        <nav className="text-sm text-muted-foreground">
          <Link href="/testlar" className="hover:underline">Testlar</Link>
          {ts.subject_slug && (<> · <Link href={`/fanlar/${ts.subject_slug}`} className="hover:underline">{ts.subject}</Link></>)}
        </nav>
        <h1 className="mt-2 text-3xl font-bold sm:text-4xl">{ts.title}</h1>
        <p className="mt-3 text-muted-foreground">
          {ts.question_count} ta savol · {ts.duration_minutes} daqiqa. Quyida {ts.questions.length} ta namunaviy savol javobi
          bilan; to&apos;liq testni vaqt bilan yechib, natija va xatolar tahlilini oling.
        </p>
        {ts.description && <p className="mt-2 text-muted-foreground">{plainText(ts.description, 600)}</p>}

        <section className="mt-8">
          <h2 className="text-xl font-semibold">Namunaviy savollar</h2>
          <ol className="mt-4 space-y-5">
            {ts.questions.map((q, i) => (
              <li key={q.id} className="rounded-card border border-[var(--border-card)] bg-[var(--surface-card)] p-5 text-foreground">
                <div className="flex gap-2 font-medium">
                  <span>{i + 1}.</span>
                  <SafeHtml className="[&_p]:m-0" html={q.body} />
                </div>
                <ul className="mt-3 space-y-1 text-sm text-[var(--text-secondary)]">
                  {q.options.map((o, j) => (
                    <li key={`${j}-${o}`} className={o === q.correct ? 'font-semibold text-[var(--brand-text)]' : ''}>
                      {o === q.correct ? '✓ ' : '• '}{o}
                    </li>
                  ))}
                </ul>
                {q.explanation && (
                  <SafeHtml className="mt-3 rounded-lg bg-[var(--ps-neutral)] p-3 text-sm text-muted-foreground [&_p]:m-0" html={q.explanation} />
                )}
              </li>
            ))}
          </ol>
        </section>

        <section className="mt-12 rounded-card bg-[var(--brand)] p-6 text-[var(--on-brand)]">
          <h2 className="text-xl font-semibold">To&apos;liq testni yeching — {ts.question_count} savol</h2>
          <p className="mt-2 text-emerald-50">Natija, xatolar tahlili va takrorlash rejasi. Ro&apos;yxatdan o&apos;tish bepul.</p>
          <Link href="/register?src=seo_testset" className="mt-4 inline-block rounded-tile bg-[var(--ps-on-ink)] px-5 py-2.5 font-semibold text-[var(--ps-ink-solid)]">
            Bepul boshlash
          </Link>
        </section>
      </main>
    </div>
  );
}
