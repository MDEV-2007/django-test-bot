'use client';

import { useState } from 'react';
import { Trash2 } from 'lucide-react';
import { apiFetch } from '@/lib/api-client';
import { useAuthStore } from '@/lib/auth-store';

/* bizness.md 14.2: o'quvchi o'z akkauntini o'chiradi. Backend shaxsiy ma'lumotni
   anonimlashtiradi va akkauntni bloklaydi; qaytarib bo'lmaydi. */
export default function DeleteAccount() {
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true);
    setError('');
    try {
      await apiFetch('/api/auth/delete-account/', { method: 'POST', body: JSON.stringify({ password, confirm }) });
      useAuthStore.getState().logout();
      window.location.href = '/';
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Xatolik');
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="ps-card space-y-3 !rounded-[28px] p-4 sm:p-5">
      <div className="flex items-center gap-3">
        <span className="inline-flex size-11 shrink-0 items-center justify-center rounded-full bg-[var(--ps-neutral)] text-[var(--ps-coral)]">
          <Trash2 className="size-5" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-[15px] font-bold">Akkauntni o&apos;chirish</p>
          <p className="text-[12.5px] text-[var(--text-muted)]">
            Ism, Telegram va boshqa shaxsiy ma&apos;lumotlar o&apos;chiriladi, hisobga qayta kirib bo&apos;lmaydi. To&apos;lovlar tarixi anonim saqlanadi.
          </p>
        </div>
        {!open && (
          <button type="button" onClick={() => setOpen(true)}
            className="shrink-0 rounded-full px-4 py-2 text-[13px] font-bold text-[var(--ps-coral)] hover:bg-[var(--ps-neutral)]">
            O&apos;chirish
          </button>
        )}
      </div>
      {open && (
        <div className="space-y-2">
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password"
            placeholder="Parol (Telegram/Google orqali kirgan bo'lsangiz — bo'sh qoldiring)"
            className="h-11 w-full rounded-xl border border-[var(--border-card)] bg-transparent px-3 text-[14px]" />
          <input value={confirm} onChange={(e) => setConfirm(e.target.value)} placeholder="Tasdiqlash uchun O'CHIRISH deb yozing"
            className="h-11 w-full rounded-xl border border-[var(--border-card)] bg-transparent px-3 text-[14px]" />
          {error && <p className="text-[13px] text-[var(--ps-coral)]">{error}</p>}
          <div className="flex gap-2">
            <button type="button" onClick={() => { setOpen(false); setError(''); }}
              className="rounded-full px-4 py-2 text-[13px] font-bold text-[var(--text-muted)]">Bekor</button>
            <button type="button" onClick={submit} disabled={busy || !confirm.trim()}
              className="rounded-full bg-[var(--ps-coral)] px-4 py-2 text-[13px] font-bold text-white disabled:opacity-50">
              {busy ? '…' : "Akkauntni butunlay o'chirish"}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
