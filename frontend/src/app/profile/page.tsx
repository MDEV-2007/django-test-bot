'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import AppShell from '@/components/AppShell';
import ProfileRail from '@/components/ProfileRail';

/* Mobil profil = desktopdagi o'ng ustun bilan bir xil kontent (bitta manba).
   Batafsil tahlil Statistika sahifasida. Desktopda profil o'ng ustunda turadi. */
export default function ProfilePage() {
  const router = useRouter();

  useEffect(() => {
    if (window.matchMedia('(min-width: 1280px)').matches) router.replace('/dashboard');
  }, [router]);

  return (
    <div className="theme-pastel min-h-screen w-full">
      <AppShell />
      <main className="page-shell flex-1 p-4 pb-28 sm:p-6">
        <ProfileRail inline />
      </main>
    </div>
  );
}
