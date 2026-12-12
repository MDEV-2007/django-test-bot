'use client';

import { useState } from 'react';
import type { FaqItem } from '@/lib/faq-data';
import { Chips } from '@/components/landing/FilterList';

// Savol matnidan bo'lim aniqlanadi: ma'lumotda alohida toifa maydoni yo'q.
const TOPICS: Record<string, RegExp> = {
  Umumiy: /./,
  Testlar: /test|rasch|xato|sertifikat|dtm|cefr/i,
  "To'lov": /bepul|premium|to['’]lov|narx|obuna/i,
  Telegram: /telegram|bot\b/i,
};

export default function FaqList({ items }: { items: FaqItem[] }) {
  const [topic, setTopic] = useState('Umumiy');
  return (
    <>
      <Chips options={Object.keys(TOPICS)} value={topic} onChange={setTopic} />
      <div className="mt-4 space-y-2">
        {items.map((f, i) => (
          <details key={f.q} open={i === 0} hidden={!TOPICS[topic].test(`${f.q} ${topic === 'Telegram' ? f.a : ''}`)} className="group rounded-3xl bg-white p-5 open:bg-[#DBD5FB]">
            <summary className="flex cursor-pointer list-none items-center justify-between gap-3 font-bold [&::-webkit-details-marker]:hidden">
              {f.q}
              <span aria-hidden className="text-2xl leading-none group-open:rotate-45">+</span>
            </summary>
            <p className="mt-2 text-sm leading-relaxed">{f.a}</p>
          </details>
        ))}
      </div>
    </>
  );
}
