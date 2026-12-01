import type { Metadata } from 'next';
import { Suspense } from 'react';
import PanelShell from '@/components/panel/PanelShell';

export const metadata: Metadata = {
  title: 'Admin panel',
  robots: { index: false, follow: false },
};

// Shell (sidebar + MFA gate) mounts once for the whole panel; pages render only after MFA passes.
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <Suspense>
      <PanelShell>{children}</PanelShell>
    </Suspense>
  );
}
