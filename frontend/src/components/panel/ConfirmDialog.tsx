'use client';

import { create } from 'zustand';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';

type Options = { title?: string; confirmLabel?: string; destructive?: boolean };
type Pending = Options & { message: string; resolve: (ok: boolean) => void };

const useConfirmStore = create<{ pending: Pending | null }>(() => ({ pending: null }));

/** Panel's replacement for window.confirm(): the same yes/no, but in the panel's own dialog,
 *  with the action named on the button and destructive actions in red.
 *  `if (!(await confirmAction("...", { destructive: true }))) return;` */
export function confirmAction(message: string, options: Options = {}) {
  // An earlier dialog still open counts as cancelled.
  useConfirmStore.getState().pending?.resolve(false);
  return new Promise<boolean>((resolve) => {
    useConfirmStore.setState({ pending: { ...options, message, resolve } });
  });
}

function close(ok: boolean) {
  const { pending } = useConfirmStore.getState();
  useConfirmStore.setState({ pending: null });
  pending?.resolve(ok);
}

/** Mounted once in PanelShell. */
export function ConfirmHost() {
  const pending = useConfirmStore((s) => s.pending);
  const destructive = pending?.destructive;
  return (
    <Dialog open={!!pending} onOpenChange={(open) => { if (!open) close(false); }}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{pending?.title ?? 'Tasdiqlang'}</DialogTitle>
          <DialogDescription className="whitespace-pre-line">{pending?.message}</DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" onClick={() => close(false)}>Bekor qilish</Button>
          <Button variant={destructive ? 'destructive' : 'default'} onClick={() => close(true)} autoFocus>
            {pending?.confirmLabel ?? (destructive ? "O'chirish" : 'Tasdiqlash')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
