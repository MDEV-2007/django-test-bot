'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Search } from 'lucide-react';
import { cn } from '@/lib/utils';

export type FilterGroup = { label: string; items: { href: string; title: string; count: number }[] };

export function Chips({ options, value, onChange }: { options: string[]; value: string; onChange: (v: string) => void }) {
  return (
    <div className="mt-4 flex gap-2 overflow-x-auto no-scrollbar">
      {options.map((o) => (
        <button
          key={o}
          type="button"
          aria-pressed={value === o}
          onClick={() => onChange(o)}
          className={cn('shrink-0 cursor-pointer rounded-full px-4 py-2.5 text-[13px] font-bold', value === o ? 'bg-[#17161D] text-white' : 'bg-white')}
        >
          {o}
        </button>
      ))}
    </div>
  );
}

/** Fan bo'yicha guruhlangan havolalar: qidiruv va fan filtri. Yashirilganlari DOM'da qoladi (SEO). */
export default function FilterList({ groups, search }: { groups: FilterGroup[]; search?: string }) {
  const [subject, setSubject] = useState('Barchasi');
  const [query, setQuery] = useState('');
  const q = query.trim().toLowerCase();
  const match = (title: string) => title.toLowerCase().includes(q);
  const visible = (g: FilterGroup) => (subject === 'Barchasi' || g.label === subject) && g.items.some((i) => match(i.title));

  return (
    <>
      {search && (
        <label className="mt-4 flex items-center gap-3 rounded-full bg-white px-5 py-3.5">
          <Search className="size-4 shrink-0 text-slate-400" aria-hidden />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={search}
            aria-label={search}
            className="w-full bg-transparent text-sm outline-none"
          />
        </label>
      )}
      <Chips options={['Barchasi', ...groups.map((g) => g.label)]} value={subject} onChange={setSubject} />
      {groups.map((g) => (
        <section key={g.label} hidden={!visible(g)} className="mt-4 rounded-[28px] bg-white p-4 sm:p-5">
          <div className="flex items-center justify-between">
            <h2 className="rounded-full bg-[#DBD5FB] px-3 py-1 text-xs font-bold">{g.label}</h2>
            <span className="text-xs text-slate-500">{g.items.length} ta</span>
          </div>
          <ul className="mt-2 divide-y divide-[#ECEAF4]">
            {g.items.map((i) => (
              <li key={i.href} hidden={!match(i.title)}>
                <Link href={i.href} className="flex items-center justify-between gap-3 py-3 text-sm font-semibold">
                  <span>{i.title}</span>
                  <span className="shrink-0 text-xs font-normal text-slate-500">{i.count} savol</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {!groups.some(visible) && <p className="mt-6 text-sm text-slate-500">Hech narsa topilmadi.</p>}
    </>
  );
}
