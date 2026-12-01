import { ChevronLeft, ChevronRight } from 'lucide-react';
import { Button } from '@/components/ui/button';

/** Previous / next for the card lists that page on the server (?page=N). Hidden on one page. */
export default function Pager({ page, numPages, onPage }: { page: number; numPages: number; onPage: (p: number) => void }) {
  if (numPages <= 1) return null;
  return (
    <div className="flex items-center justify-between gap-3 text-sm">
      <span className="text-muted-foreground">{page}-sahifa / {numPages}</span>
      <div className="flex gap-2">
        <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>
          <ChevronLeft className="size-4" /> Oldingi
        </Button>
        <Button variant="outline" size="sm" disabled={page >= numPages} onClick={() => onPage(page + 1)}>
          Keyingi <ChevronRight className="size-4" />
        </Button>
      </div>
    </div>
  );
}
