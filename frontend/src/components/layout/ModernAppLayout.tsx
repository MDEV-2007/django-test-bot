'use client';

import React, { useEffect, useState } from 'react';
import Sidebar from '@/components/Sidebar';
import BuddyStreakModal from '@/components/gamification/BuddyStreakModal';
import ModernTopbar from './ModernTopbar';
import MobileTabBar from '@/components/MobileTabBar';
import StreakModal from '@/components/student/StreakModal';
import CosmeticTheme from '@/components/student/CosmeticTheme';
import CommandPalette from '@/components/CommandPalette';
import { useAuthStore } from '@/lib/auth-store';

interface ModernAppLayoutProps {
  children: React.ReactNode;
  user?: any;
  unreadCount?: number;
  onNotificationsClick?: () => void;
  onLogout?: () => void;
  /** "pastel" — editorial pastel tema (hozircha faqat Dashboard). */
  variant?: 'default' | 'pastel';
  /** Do'stlik Zanjiri modalini ochish so'rovi (taklif havolasi yoki ?open_buddy=1).
   *  `code` berilsa "Bog'lanish" maydoniga oldindan yoziladi. */
  buddyRequest?: { code?: string } | null;
  /** Chat kabi sahifalar uchun: 1180px chegarasiz. */
  fluid?: boolean;
}

export default function ModernAppLayout({
  children,
  user: userProp,
  unreadCount = 0,
  onNotificationsClick,
  variant = 'default',
  buddyRequest,
  fluid = false,
}: ModernAppLayoutProps) {
  const storeUser = useAuthStore((s) => s.user);
  const user = userProp ?? storeUser;
  const [streakModalOpen, setStreakModalOpen] = useState(false);
  const [buddyModalOpen, setBuddyModalOpen] = useState(false);

  useEffect(() => {
    if (buddyRequest) setBuddyModalOpen(true);
  }, [buddyRequest]);

  return (
    <div
      className={
        variant === 'pastel'
          ? 'theme-pastel min-h-screen w-full text-foreground'
          : 'min-h-screen w-full bg-background text-foreground transition-colors duration-200'
      }
    >
      <CosmeticTheme />

      <Sidebar user={user} />

      <div className="relative flex min-h-[var(--tg-viewport,100dvh)]">
        {/* Main Content Column with safe-area bottom spacing for MobileTabBar */}
        <div className="flex flex-1 flex-col min-w-0 lg:pl-[19.25rem] pb-28 lg:pb-6">
          {/* Topbar */}
          <ModernTopbar
            // Header to'liq kenglikda (sidebar ostidan o'tadi), kontent esa sidebar'dan keyin boshlanadi.
            className="lg:-ml-[19.25rem] lg:w-[calc(100%+19.25rem)] lg:pl-[19.25rem]!"
            user={user}
            unreadCount={unreadCount}
            onNotificationsClick={onNotificationsClick}
            onStreakClick={() => setStreakModalOpen(true)}
            onSearchClick={() => {
              document.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', ctrlKey: true }));
            }}
          />

          {/* Page Main Content Area */}
          <main className={`flex-1 w-full ${fluid ? '' : 'max-w-[1180px]'} mx-auto px-[18px] pt-1 pb-4 sm:px-6 lg:pl-0 space-y-4 lg:space-y-6 min-w-0`}>
            {children}
          </main>
        </div>
      </div>

      {/* Floating Mobile Tab Bar on Phones (hidden when mobile drawer is open) */}
      <MobileTabBar />

      {/* Command Palette */}
      <CommandPalette />

      {/* Streak Modal */}
      {user && (
        <StreakModal
          open={streakModalOpen}
          onOpenChange={setStreakModalOpen}
          user={user}
          onOpenBuddy={() => {
            setStreakModalOpen(false);
            setBuddyModalOpen(true);
          }}
        />
      )}

      {/* Do'stlik Zanjiri — streak modalidan ochiladi */}
      <BuddyStreakModal
        open={buddyModalOpen}
        onOpenChange={setBuddyModalOpen}
        initialJoinCode={buddyRequest?.code}
      />
    </div>
  );
}
