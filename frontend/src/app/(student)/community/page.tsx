'use client';

import React, { Suspense, useEffect } from 'react';
import { useSearchParams } from 'next/navigation';
import { useFeatureFlags } from '@/lib/features';
import HubSegments from '@/components/hub/HubSegments';
import CommunityFeedPage from '@/app/(student)/feed/page';
import ReelsPage from '@/app/(student)/reels/page';
import BattlesPage from '@/app/(student)/battles/page';
import LeaderboardPage from '@/app/(student)/leaderboard/page';

/* Hamjamiyat hubi (SPEC §2.4). To'rt segment mavjud sahifalarni tab sifatida ko'rsatadi:
   Lenta (/feed), Reels (/reels), Arena (/battles), Reyting (/leaderboard).
   Eski yo'llar o'zgarishsiz ishlaydi. */

function CommunityHub() {
  const params = useSearchParams();
  const { isEnabled, refresh } = useFeatureFlags();
  useEffect(() => { refresh(); }, [refresh]);

  const segments = [
    { id: 'feed', label: 'Lenta', enabled: true },
    { id: 'reels', label: 'Reels', enabled: true },
    { id: 'arena', label: 'Arena', enabled: isEnabled('battles') },
    { id: 'leaderboard', label: 'Reyting', enabled: true },
  ];
  const requested = params.get('section');
  const active = segments.some((s) => s.id === requested && s.enabled) ? (requested as string) : 'feed';

  return (
    <div className="ilm-hub-offset">
      <div className="ps-hub mx-auto w-full max-w-7xl space-y-4 px-3.5 pt-4 sm:px-6 lg:px-8">
        <header className="space-y-1">
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">Hamjamiyat</h1>
          <p className="text-sm text-muted-foreground">Lenta, reels, arena va reyting — bir joyda.</p>
        </header>

        <HubSegments segments={segments} active={active} ariaLabel="Hamjamiyat bo'limlari" />

        <div className="ilm-hub-embed">
          {active === 'feed' && <CommunityFeedPage />}
          {active === 'reels' && <div className="ilm-hub-reels"><ReelsPage /></div>}
        </div>
        {active === 'arena' && <BattlesPage />}
        {active === 'leaderboard' && <LeaderboardPage />}
      </div>
    </div>
  );
}

export default function CommunityHubPage() {
  return (
    <Suspense fallback={null}>
      <CommunityHub />
    </Suspense>
  );
}
