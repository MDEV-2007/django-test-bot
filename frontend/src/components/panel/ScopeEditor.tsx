'use client';

import { useEffect, useState } from 'react';
import { KeyRound } from 'lucide-react';
import { toast } from 'sonner';
import { apiFetch } from '@/lib/api-client';
import { useAuthStore } from '@/lib/auth-store';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';

type ScopeData = { is_superadmin: boolean; available: { key: string; label: string }[]; scopes: string[] };

/** Superadmin-only card on a user's page: which panel modules this person may open. */
export default function ScopeEditor({ userId }: { userId: string }) {
  const viewerIsSuper = useAuthStore((s) => s.user?.is_superadmin);
  const [data, setData] = useState<ScopeData | null>(null);
  const [picked, setPicked] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!viewerIsSuper) return;
    apiFetch<ScopeData>(`/api/panel/users/${userId}/scopes/`)
      .then((d) => { setData(d); setPicked(d.scopes); })
      .catch(() => {});
  }, [userId, viewerIsSuper]);

  if (!viewerIsSuper || !data) return null;

  const dirty = [...picked].sort().join() !== [...data.scopes].sort().join();
  const save = async () => {
    setSaving(true);
    try {
      const d = await apiFetch<ScopeData>(`/api/panel/users/${userId}/scopes/`, {
        method: 'POST', body: JSON.stringify({ scopes: picked }),
      });
      setData(d);
      setPicked(d.scopes);
      toast.success(d.scopes.length ? 'Panel ruxsatlari saqlandi' : 'Panelga kirish olib tashlandi');
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Saqlanmadi');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base"><KeyRound className="size-4" /> Panel ruxsatlari</CardTitle>
        <CardDescription>
          {data.is_superadmin
            ? "Super Admin: barcha bo'limlar ochiq."
            : "Belgilangan bo'limlar shu foydalanuvchiga panelda ochiladi (MFA bilan). Pul tasdiqlash, impersonatsiya, parol, rollar, backup, flaglar, sozlamalar, xabarlar va audit jurnali doim faqat Super Admin'da."}
        </CardDescription>
      </CardHeader>
      {!data.is_superadmin && (
        <CardContent className="space-y-4">
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {data.available.map((s) => (
              <label key={s.key} className="flex cursor-pointer items-center gap-2 rounded-md border border-border px-3 py-2 text-sm hover:bg-muted/60">
                <Checkbox
                  checked={picked.includes(s.key)}
                  onCheckedChange={(on) => setPicked((p) => (on ? [...p, s.key] : p.filter((x) => x !== s.key)))}
                />
                {s.label}
              </label>
            ))}
          </div>
          <Button size="sm" onClick={save} disabled={!dirty || saving}>{saving ? 'Saqlanmoqda…' : 'Saqlash'}</Button>
        </CardContent>
      )}
    </Card>
  );
}
