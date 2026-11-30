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

/** Ichki (konteynerlar orasidagi) http so'rov uchun: prod Django SECURE_SSL_REDIRECT bilan har bir
 *  http so'rovni https://web:8000 ga yo'naltiradi va so'rov yiqiladi. Tashqi TLS nginx'da tugaydi,
 *  nginx ham aynan shu sarlavhani qo'yadi (SECURE_PROXY_SSL_HEADER). */
export const INTERNAL_HEADERS = { 'X-Forwarded-Proto': 'https' };

async function getJson<T>(path: string): Promise<T | null> {
  try {
    const base = process.env.BACKEND_ORIGIN || 'http://127.0.0.1:8001';
    const res = await fetch(`${base}${path}`, {
      headers: INTERNAL_HEADERS,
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

export type PublicSubjectSummary = { slug: string; name: string; question_count: number };
export type PublicSubject = PublicSubjectSummary & {
  topics: { slug: string; title: string; question_count: number }[];
  questions: PublicTopic['questions'];
};

export async function loadPublicSubjects(): Promise<PublicSubjectSummary[]> {
  return (await getJson<{ subjects: PublicSubjectSummary[] }>('/api/public/subjects/'))?.subjects ?? [];
}

export async function loadPublicSubject(slug: string): Promise<PublicSubject | null> {
  return getJson<PublicSubject>(`/api/public/subjects/${encodeURIComponent(slug)}/`);
}

export type PublicTestSetSummary = {
  slug: string; title: string; subject: string; subject_slug: string; question_count: number;
};
export type PublicTestSet = PublicTestSetSummary & {
  description: string;
  duration_minutes: number;
  questions: PublicTopic['questions'];
};

export async function loadPublicTestSets(): Promise<PublicTestSetSummary[]> {
  return (await getJson<{ testsets: PublicTestSetSummary[] }>('/api/public/testsets/'))?.testsets ?? [];
}

export async function loadPublicTestSet(slug: string): Promise<PublicTestSet | null> {
  return getJson<PublicTestSet>(`/api/public/testsets/${encodeURIComponent(slug)}/`);
}
