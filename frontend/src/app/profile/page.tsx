'use client';

import AppShell from '@/components/AppShell';
import ProfileRail from '@/components/ProfileRail';

/* Profil mazmuni ProfileRail ichida; batafsil tahlil Statistika sahifasida. */
export default function ProfilePage() {

  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="page-shell flex-1 p-4 pb-28 sm:p-6">
        <ProfileRail inline />
      </main>
    </div>
  );
}
