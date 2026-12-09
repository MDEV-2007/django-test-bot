'use client';

import React, { Suspense, useEffect } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { useFeatureFlags } from '@/lib/features';
import HubSegments from '@/components/hub/HubSegments';
import TestsPage from '@/app/(student)/tests/page';
import StudyRoomPage from '@/app/(student)/study/page';
import RevisionPage from '@/app/(student)/tests/revision/page';

/* O'rganish hubi (SPEC §2.4). Uch segment mavjud sahifalarni tab sifatida ko'rsatadi:
   Sinovlar (/tests), O'rganish (/study), Takrorlash (/tests/revision).
   Eski yo'llar o'zgarishsiz ishlaydi. */

const QUICK = [
  { href: '/sprint', label: 'Sprint', flag: 'tests' },
  { href: '/flashcards', label: 'Flashcards', flag: 'learning' },
  { href: '/mentor', label: 'AI Mentor', flag: 'learning' },
  { href: '/library', label: 'Kutubxona', flag: 'learning' },
  { href: '/dtm-test', label: 'DTM test', flag: 'tests' },
  { href: '/cefr', label: 'CEFR', flag: 'tests' },
  { href: '/milliy-sertifikat', label: 'Milliy sertifikat', flag: 'tests' },
  { href: '/games/timeline', label: "Tarix sayohati", flag: 'learning' },
  { href: '/games/map', label: 'Xarita', flag: 'learning' },
  { href: '/tests/mistakes', label: 'Xatolar daftari', flag: 'tests' },
];

function LearnHub() {
  const params = useSearchParams();
  const { isEnabled, refresh } = useFeatureFlags();
  useEffect(() => { refresh(); }, [refresh]);

  const segments = [
    { id: 'tests', label: 'Sinovlar', enabled: isEnabled('tests') },
    { id: 'study', label: "O'rganish", enabled: isEnabled('learning') },
    { id: 'revision', label: 'Takrorlash', enabled: isEnabled('learning') },
  ];
  const requested = params.get('section');
  const firstEnabled = segments.find((s) => s.enabled)?.id ?? 'tests';
  const active = segments.some((s) => s.id === requested && s.enabled) ? (requested as string) : firstEnabled;

  return (
    <div className="ilm-hub-offset">
      <div className="ps-hub mx-auto w-full max-w-7xl space-y-4 px-3.5 pt-4 sm:px-6 lg:px-8">
        <header className="space-y-1">
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">O&apos;rganish</h1>
          <p className="text-sm text-muted-foreground">Testlar, o&apos;quv xonasi va takrorlash — bir joyda.</p>
        </header>

        <HubSegments segments={segments} active={active} ariaLabel="O'rganish bo'limlari" />

        {active === 'tests' && <TestsPage />}
        {active === 'study' && <StudyRoomPage />}
        {active === 'revision' && <RevisionPage />}

        <section aria-label="Tezkor kirish" className="mx-auto w-full max-w-7xl px-3.5 pb-28 sm:px-6 lg:px-8">
          <h2 className="mb-3 text-sm font-semibold text-muted-foreground">Tezkor kirish</h2>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-5">
            {QUICK.filter((q) => isEnabled(q.flag)).map((q) => (
              <Link
                key={q.href}
                href={q.href}
                className="rounded-tile border border-border bg-card px-4 py-3 text-sm font-semibold text-foreground shadow-2xs transition-colors hover:border-primary/40"
              >
                {q.label}
              </Link>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}

export default function LearnHubPage() {
  return (
    <Suspense fallback={null}>
      <LearnHub />
    </Suspense>
  );
}
