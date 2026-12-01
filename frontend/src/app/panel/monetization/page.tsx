import { redirect } from 'next/navigation';

// Eski /panel/monetization?tab=... havolalari (xatcho'plar) har tabning yangi sahifasiga.
const TARGET: Record<string, string> = {
  deposits: '/panel/ads/deposits',
  fraud: '/panel/ads/fraud',
  partners: '/panel/partners',
  events: '/panel/exams/events',
};

export default async function Page({ searchParams }: { searchParams: Promise<{ tab?: string }> }) {
  const { tab } = await searchParams;
  redirect(TARGET[tab ?? ''] ?? TARGET.deposits);
}
