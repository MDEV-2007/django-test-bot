/** Ochiq mavzu sahifalari (/mavzular) uchun server tomonidagi o'qish. Backend: /api/public/topics/. */
export type PublicTopicSummary = { slug: string; title: string; subject: string; question_count: number };
export type PublicTopic = PublicTopicSummary & {
  description: string;
  facts: { term: string; definition: string }[];
  traps: { wrong: string; correct: string; explanation: string }[];
  questions: { id: number; body: string; options: string[]; correct: string; explanation: string; source: string }[];
};

export const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL || 'https://ilmildizi.uz';
const REVALIDATE_SECONDS = 3600;

async function getJson<T>(path: string): Promise<T | null> {
  try {
    const base = process.env.BACKEND_ORIGIN || 'http://127.0.0.1:8001';
    const res = await fetch(`${base}${path}`, {
      signal: AbortSignal.timeout(4000),
      next: { revalidate: REVALIDATE_SECONDS },
    });
    return res.ok ? ((await res.json()) as T) : null;
  } catch {
    return null;
  }
}

export async function loadPublicTopics(): Promise<PublicTopicSummary[]> {
  return (await getJson<{ topics: PublicTopicSummary[] }>('/api/public/topics/'))?.topics ?? [];
}

export async function loadPublicTopic(slug: string): Promise<PublicTopic | null> {
  return getJson<PublicTopic>(`/api/public/topics/${encodeURIComponent(slug)}/`);
}

/** HTML teglarsiz qisqa matn (meta description, JSON-LD uchun). */
export function plainText(html: string, max = 300): string {
  const text = html.replace(/<[^>]+>/g, ' ').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ').trim();
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}
