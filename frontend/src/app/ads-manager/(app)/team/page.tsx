'use client';

import { useCallback, useEffect, useState } from 'react';
import { ErrorNote, Field, inputCls, PageTitle, Panel, PanelHeader, SkeletonRows } from '@/components/ads/ui';
import { Button } from '@/components/ui/button';
import { apiFetch } from '@/lib/api-client';

type Role = 'manager' | 'viewer';
type Member = { id: number; username: string; name: string; role: Role; created_at: string | null };
type Team = { owner: string | null; role: 'owner' | Role | null; members: Member[] };

const ROLE_LABEL: Record<Role, string> = { manager: 'Menejer', viewer: 'Kuzatuvchi' };
const ROLE_HELP: Record<Role, string> = {
  manager: "Kampaniyalar va lidlar bilan ishlaydi. Billing, profil va jamoa — yo'q.",
  viewer: "Faqat ko'radi. Lidlarning ism va telefoni yashirin, eksport yo'q.",
};
const json = (method: string, body?: unknown) => ({ method, body: body ? JSON.stringify(body) : undefined });

export default function TeamPage() {
  const [team, setTeam] = useState<Team | null>(null);
  const [error, setError] = useState('');
  const [username, setUsername] = useState('');
  const [role, setRole] = useState<Role>('viewer');
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    apiFetch<Team>('/api/v1/advertiser/team/').then(setTeam).catch((e) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  async function run(fn: () => Promise<unknown>) {
    setBusy(true);
    setError('');
    try {
      await fn();
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setBusy(false);
    }
  }

  const isOwner = team?.role === 'owner';
  return (
    <>
      <PageTitle title="Jamoa" description="Markaz xodimlarini rol bilan qo'shing. Billing va jamoani faqat egasi boshqaradi." />
      {error && <ErrorNote message={error} />}
      {!team ? <SkeletonRows rows={3} /> : (
        <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
          <Panel>
            <PanelHeader title="A'zolar" description={team.owner ? `Egasi: @${team.owner}` : undefined} />
            {team.members.length === 0 ? (
              <p className="px-5 py-4 text-[14px] text-[var(--text-muted)]">Hali xodim qo&apos;shilmagan.</p>
            ) : (
              <ul className="divide-y divide-[var(--border-card)]">
                {team.members.map((m) => (
                  <li key={m.id} className="flex flex-wrap items-center gap-3 px-5 py-3 text-[14px]">
                    <div className="min-w-0 flex-1">
                      <div className="font-medium">{m.name || m.username} <span className="text-[var(--text-muted)]">@{m.username}</span></div>
                      <div className="text-[12.5px] text-[var(--text-muted)]">{ROLE_HELP[m.role]}</div>
                    </div>
                    {isOwner ? (
                      <>
                        <select className={inputCls + ' w-36'} value={m.role} disabled={busy}
                          onChange={(e) => run(() => apiFetch(`/api/v1/advertiser/team/${m.id}/`, json('PATCH', { role: e.target.value })))}>
                          <option value="manager">{ROLE_LABEL.manager}</option>
                          <option value="viewer">{ROLE_LABEL.viewer}</option>
                        </select>
                        <Button size="sm" variant="outline" disabled={busy}
                          onClick={() => run(() => apiFetch(`/api/v1/advertiser/team/${m.id}/`, json('DELETE')))}>Olib tashlash</Button>
                      </>
                    ) : <span className="text-[13px]">{ROLE_LABEL[m.role]}</span>}
                  </li>
                ))}
              </ul>
            )}
          </Panel>
          {isOwner && (
            <Panel>
              <PanelHeader title="Xodim qo'shish" description="Xodim avval IlmIldizi'da ro'yxatdan o'tgan bo'lishi kerak." />
              <form className="space-y-4 px-5 py-4" onSubmit={(e) => {
                e.preventDefault();
                run(async () => {
                  await apiFetch('/api/v1/advertiser/team/', json('POST', { username, role }));
                  setUsername('');
                });
              }}>
                <Field label="Login (username)" htmlFor="tm-user">
                  <input id="tm-user" className={inputCls} value={username} onChange={(e) => setUsername(e.target.value)} required />
                </Field>
                <Field label="Rol" htmlFor="tm-role" hint={ROLE_HELP[role]}>
                  <select id="tm-role" className={inputCls} value={role} onChange={(e) => setRole(e.target.value as Role)}>
                    <option value="viewer">{ROLE_LABEL.viewer}</option>
                    <option value="manager">{ROLE_LABEL.manager}</option>
                  </select>
                </Field>
                <Button type="submit" disabled={busy || !username.trim()}>Qo&apos;shish</Button>
              </form>
            </Panel>
          )}
        </div>
      )}
    </>
  );
}
