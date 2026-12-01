import { create } from 'zustand';
import { apiFetch } from '@/lib/api-client';

export type InboxItem = { key: string; label: string; href: string; count: number; oldest: string | null };
type Inbox = { total: number; items: InboxItem[] };

/* Shared by the sidebar badges, the topbar bell and /panel/inbox, so one request feeds all three. */
export const useInbox = create<{ data: Inbox | null; error: boolean; load: () => Promise<void> }>((set) => ({
  data: null,
  error: false,
  load: async () => {
    try {
      set({ data: await apiFetch<Inbox>('/api/panel/inbox/'), error: false });
    } catch {
      set({ error: true });
    }
  },
}));

/** Hours since the oldest item arrived; null when the queue has no timestamp. */
export function ageHours(oldest: string | null) {
  return oldest ? (Date.now() - new Date(oldest).getTime()) / 3_600_000 : null;
}

export function ageLabel(hours: number) {
  if (hours < 1) return 'hozirgina';
  if (hours < 24) return `${Math.floor(hours)} soat`;
  return `${Math.floor(hours / 24)} kun`;
}

/** SLA colour: older than a day is late, older than three days is overdue. */
export function slaTone(hours: number | null) {
  if (hours === null) return 'text-muted-foreground';
  if (hours >= 72) return 'text-[var(--danger-text)]';
  if (hours >= 24) return 'text-[var(--warning-text)]';
  return 'text-muted-foreground';
}
