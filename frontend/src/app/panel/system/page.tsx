import { redirect } from 'next/navigation';

// Eski /panel/system?tab=... havolalari (xatcho'plar) har tabning yangi sahifasiga.
const TARGET: Record<string, string> = {
  health: '/panel/system/health',
  anticheat: '/panel/exams/anticheat',
  backup: '/panel/system/backup',
  ai: '/panel/system/ai',
};

export default async function Page({ searchParams }: { searchParams: Promise<{ tab?: string }> }) {
  const { tab } = await searchParams;
  redirect(TARGET[tab ?? ''] ?? TARGET.health);
}
