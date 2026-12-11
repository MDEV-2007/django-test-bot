import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import LandingNav from '@/components/landing/LandingNav';
import { loadPublicTopic, plainText, SITE_URL } from '@/lib/publicTopics';
import SafeHtml from '@/components/SafeHtml';

// Har so'rovda chiziladi; backend javobi lib/publicTopics da 1 soat keshlanadi. Build paytida
// backend yo'q — sahifa bo'sh ro'yxat bilan keshlanib qolmasin.
export const dynamic = 'force-dynamic';

type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const topic = await loadPublicTopic(slug);
  if (!topic) return { title: 'Mavzu topilmadi', robots: { index: false } };
  const title = `${topic.title} — test savollari va javoblar (${topic.subject})`;
  const description = topic.description
    ? plainText(topic.description, 155)
    : `${topic.title} mavzusi bo'yicha ${topic.question_count} ta test savoli, to'g'ri javoblar va izohlar. Milliy sertifikat va DTMga tayyorgarlik.`;
  return {
    title,
    description,
    alternates: { canonical: `/mavzular/${topic.slug}` },
    robots: { index: true, follow: true },
    openGraph: { type: 'article', locale: 'uz_UZ', url: `${SITE_URL}/mavzular/${topic.slug}`, siteName: 'IlmIldizi', title, description },
  };
}

export default async function TopicPage({ params }: Props) {
  const { slug } = await params;
  const topic = await loadPublicTopic(slug);
  if (!topic) notFound();

  // Savol-javoblar FAQPage sifatida: qidiruv va AI tizimlari javobni to'g'ridan-to'g'ri o'qiy oladi.
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    name: `${topic.title} — test savollari va javoblar`,
    mainEntity: topic.questions.map((q) => ({
      '@type': 'Question',
      name: plainText(q.body, 500),
      acceptedAnswer: {
        '@type': 'Answer',
        text: [q.correct, plainText(q.explanation, 600)].filter(Boolean).join('. '),
      },
    })),
  };

  return (
    <div className="theme-pastel min-h-screen text-foreground antialiased">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }} />
      <LandingNav />
      <main className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
        <nav className="text-sm text-muted-foreground">
          <Link href="/mavzular" className="hover:underline">Mavzular</Link> · {topic.subject}
        </nav>
        <h1 className="mt-2 text-3xl font-bold sm:text-4xl">{topic.title}: test savollari va javoblar</h1>
        {topic.description && <p className="mt-3 text-muted-foreground">{plainText(topic.description, 600)}</p>}

        {topic.facts.length > 0 && (
          <section className="mt-8">
            <h2 className="text-xl font-semibold">Asosiy faktlar</h2>
            <ul className="mt-3 list-disc space-y-1.5 pl-5 text-[var(--text-secondary)]">
              {topic.facts.map((f) => (
                <li key={f.term}><strong>{f.term}</strong>{f.definition ? ` — ${f.definition}` : ''}</li>
              ))}
            </ul>
          </section>
        )}

        {topic.traps.length > 0 && (
          <section className="mt-8">
            <h2 className="text-xl font-semibold">Ko&apos;p uchraydigan xatolar</h2>
            <ul className="mt-3 space-y-2 text-[var(--text-secondary)]">
              {topic.traps.map((t, i) => (
                <li key={i}>
                  {t.wrong && <span className="text-rose-700 line-through">{t.wrong}</span>}{t.wrong && ' → '}
                  <strong>{t.correct}</strong>{t.explanation ? ` — ${t.explanation}` : ''}
                </li>
              ))}
            </ul>
          </section>
        )}

        <section className="mt-10">
          <h2 className="text-xl font-semibold">Namunaviy test savollari</h2>
          <ol className="mt-4 space-y-5">
            {topic.questions.map((q, i) => (
              <li key={q.id} className="rounded-card border border-[var(--border-card)] bg-[var(--surface-card)] p-5 text-foreground">
                <div className="flex gap-2 font-medium">
                  <span>{i + 1}.</span>
                  <SafeHtml className="[&_p]:m-0" html={q.body} />
                </div>
                <ul className="mt-3 space-y-1 text-sm text-[var(--text-secondary)]">
                  {q.options.map((o) => (
                    <li key={o} className={o === q.correct ? 'font-semibold text-[var(--brand-text)]' : ''}>
                      {o === q.correct ? '✓ ' : '• '}{o}
                    </li>
                  ))}
                </ul>
                {q.explanation && (
                  <SafeHtml className="mt-3 rounded-lg bg-[var(--ps-neutral)] p-3 text-sm text-muted-foreground [&_p]:m-0" html={q.explanation} />
                )}
                {q.source && <p className="mt-2 text-xs text-muted-foreground">Manba: {q.source}</p>}
              </li>
            ))}
          </ol>
        </section>

        <section className="mt-12 rounded-card bg-[var(--brand)] p-6 text-[var(--on-brand)]">
          <h2 className="text-xl font-semibold">Bu mavzudan {topic.question_count} ta savolni yeching</h2>
          <p className="mt-2 text-emerald-50">
            Xatolaringiz tahlil qilinadi, takrorlash rejasi tuziladi va ball prognozingiz ko&apos;rsatiladi. Bepul.
          </p>
          <Link href="/register?src=geo_topic" className="mt-4 inline-block rounded-tile bg-[var(--ps-on-ink)] px-5 py-2.5 font-semibold text-[var(--ps-ink-solid)]">
            Bepul boshlash
          </Link>
        </section>
      </main>
    </div>
  );
}
