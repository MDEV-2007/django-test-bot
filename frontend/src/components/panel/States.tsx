import { AlertTriangle, Inbox } from 'lucide-react';
import { Button } from '@/components/ui/button';

/* The panel's empty and error blocks: say what happened and what to do next. */

export function EmptyState({ title, hint, action }: { title: string; hint?: string; action?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-1.5 px-4 py-12 text-center">
      <Inbox className="mb-1 size-8 text-muted-foreground/50" strokeWidth={1.5} />
      <p className="text-sm font-medium text-foreground">{title}</p>
      {hint && <p className="max-w-sm text-xs text-muted-foreground">{hint}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  return (
    <div className="flex flex-col items-center gap-1.5 px-4 py-12 text-center">
      <AlertTriangle className="mb-1 size-8 text-[var(--warning-text)]" strokeWidth={1.5} />
      <p className="text-sm font-medium text-foreground">Ma&apos;lumotni yuklab bo&apos;lmadi</p>
      {message && <p className="max-w-sm text-xs text-muted-foreground">{message}</p>}
      {onRetry && <Button variant="outline" size="sm" className="mt-2" onClick={onRetry}>Qayta urinish</Button>}
    </div>
  );
}
