'use client';

import { Fragment } from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';

/**
 * Mentor javobini o'qishga qulay ko'rinishda chizadi.
 *
 * Model javobni yengil markdown bilan qaytaradi: qalin ajratmalar, `-` yoki `1.` bilan
 * boshlangan ro'yxatlar, bo'sh qator bilan ajratilgan xatboshilar. Ilgari bularning
 * hammasi bitta <p> ichida xom holda chiqar edi — `**Amir Temur**` shundoq yulduzchalari
 * bilan ko'rinardi.
 *
 * Jadvallar (`| a | b |`), sarlavhalar (`#`), iqtiboslar (`>`), `kod` va *kursiv* ham chiziladi.
 * Formulalar: $x^2$, \\(x\\), $$...$$ va \\[...\\] — KaTeX (trust: false, xato bo'lsa xom matn).
 *
 * Ataylab to'liq markdown ishlovchisi emas: chatga faqat shu shakllar keladi, kutubxona
 * qo'shish esa bundle'ni oshiradi va HTML kiritilishiga yo'l ochadi. Bu yerda hech qachon
 * HTML yaratilmaydi — hamma narsa React tugunlari, ya'ni model matni bilan sahifaga
 * skript kirita olmaydi.
 */

// **qalin**, `kod`, *kursiv* / _kursiv_ — bitta o'tishda.
const INLINE = /\*\*(.+?)\*\*|`([^`]+)`|(?<![\w*])\*(?!\s)([^*]+?)\*(?![\w*])|(?<!\w)_(?!\s)([^_]+?)_(?!\w)/g;

// $$...$$, \[...\], \(...\), $...$ — ichida bo'sh joy bilan boshlanmasin/tugamasin.
const MATH = /\$\$([^$]+?)\$\$|\\\[(.+?)\\\]|\\\((.+?)\\\)|(?<![\w$])\$(?!\s)([^$\n]+?)(?<!\s)\$(?![\w$])/g;

function Formula({ tex, display }: { tex: string; display: boolean }) {
  let html: string;
  try {
    // KaTeX matnni o'zi escape qiladi; trust: false — \href, \url va HTML buyruqlari o'chiq.
    html = katex.renderToString(tex, { displayMode: display, throwOnError: true, trust: false, strict: 'ignore', maxSize: 20, maxExpand: 200 });
  } catch {
    return <code className="font-mono text-[0.9em]">{tex}</code>;
  }
  const Tag = display ? 'div' : 'span';
  return <Tag className={display ? 'my-2 overflow-x-auto' : undefined} dangerouslySetInnerHTML={{ __html: html }} />;
}

function withBold(text: string, keyPrefix: string) {
  const parts: React.ReactNode[] = [];
  let last = 0;
  for (const match of text.matchAll(MATH)) {
    const at = match.index ?? 0;
    if (at > last) parts.push(...inline(text.slice(last, at), `${keyPrefix}-t${at}`));
    const display = match[1] !== undefined || match[2] !== undefined;
    parts.push(<Formula key={`${keyPrefix}-m${at}`} tex={(match[1] ?? match[2] ?? match[3] ?? match[4]).trim()} display={display} />);
    last = at + match[0].length;
  }
  if (last === 0) return inline(text, keyPrefix);
  if (last < text.length) parts.push(...inline(text.slice(last), `${keyPrefix}-t${last}`));
  return parts;
}

function inline(text: string, keyPrefix: string) {
  const parts: React.ReactNode[] = [];
  let last = 0;
  for (const match of text.matchAll(INLINE)) {
    const at = match.index ?? 0;
    if (at > last) parts.push(text.slice(last, at));
    const key = `${keyPrefix}-i${at}`;
    if (match[1] !== undefined) parts.push(<strong key={key} className="font-semibold">{match[1]}</strong>);
    else if (match[2] !== undefined)
      parts.push(<code key={key} className="rounded-md bg-black/[0.06] px-1.5 py-0.5 font-mono text-[0.9em] dark:bg-white/10">{match[2]}</code>);
    else parts.push(<em key={key}>{match[3] ?? match[4]}</em>);
    last = at + match[0].length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts.length ? parts : [text];
}

type Block =
  | { kind: 'p'; lines: string[] }
  | { kind: 'ul'; items: string[] }
  | { kind: 'ol'; items: string[] }
  | { kind: 'h'; level: number; text: string }
  | { kind: 'quote'; lines: string[] }
  | { kind: 'table'; rows: string[][] }
  | { kind: 'code'; lines: string[] };

const cells = (line: string) => line.replace(/^\|/, '').replace(/\|$/, '').split('|').map((c) => c.trim());
const isTableSeparator = (line: string) => /^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?$/.test(line);

function toBlocks(text: string): Block[] {
  const blocks: Block[] = [];
  let fence: { kind: 'code'; lines: string[] } | null = null;
  for (const rawLine of text.split('\n')) {
    const line = rawLine.trim();
    // ``` ... ``` — qatorlar o'z holicha qoladi (ilgari bitta xatboshiga qo'shilib, ASCII grafik devorga aylanardi).
    if (line.startsWith('```')) {
      if (fence) fence = null;
      else { fence = { kind: 'code', lines: [] }; blocks.push(fence); }
      continue;
    }
    if (fence) { fence.lines.push(rawLine.trimEnd()); continue; }
    if (!line) {
      // Bo'sh qator — joriy blokni yopadi.
      if (blocks.length && blocks[blocks.length - 1].kind === 'p') blocks.push({ kind: 'p', lines: [] });
      continue;
    }
    const heading = line.match(/^(#{1,4})\s+(.*)$/);
    const quote = line.match(/^>\s?(.*)$/);
    const tableRow = line.startsWith('|') && line.endsWith('|') && line.length > 2;
    const bullet = line.match(/^[-*•]\s+(.*)$/);
    const numbered = line.match(/^\d+[.)]\s+(.*)$/);
    const last = blocks[blocks.length - 1];

    if (tableRow) {
      if (isTableSeparator(line)) continue;
      if (last?.kind === 'table') last.rows.push(cells(line));
      else blocks.push({ kind: 'table', rows: [cells(line)] });
    } else if (/^(-{3,}|\*{3,}|_{3,})$/.test(line)) {
      blocks.push({ kind: 'p', lines: [] });
    } else if (heading) {
      blocks.push({ kind: 'h', level: heading[1].length, text: heading[2].replace(/#+$/, '').trim() });
    } else if (quote) {
      if (last?.kind === 'quote') last.lines.push(quote[1]);
      else blocks.push({ kind: 'quote', lines: [quote[1]] });
    } else if (bullet) {
      if (last?.kind === 'ul') last.items.push(bullet[1]);
      else blocks.push({ kind: 'ul', items: [bullet[1]] });
    } else if (numbered) {
      if (last?.kind === 'ol') last.items.push(numbered[1]);
      else blocks.push({ kind: 'ol', items: [numbered[1]] });
    } else if (last?.kind === 'p') {
      last.lines.push(line);
    } else {
      blocks.push({ kind: 'p', lines: [line] });
    }
  }
  return blocks.filter((b) => {
    if (b.kind === 'p' || b.kind === 'quote' || b.kind === 'code') return b.lines.length > 0;
    if (b.kind === 'ul' || b.kind === 'ol') return b.items.length > 0;
    if (b.kind === 'table') return b.rows.length > 0;
    return b.text.length > 0;
  });
}

export function MentorMessage({ text }: { text: string }) {
  const blocks = toBlocks(text);
  if (!blocks.length) return null;

  return (
    <div className="space-y-2.5">
      {blocks.map((block, i) => {
        if (block.kind === 'table') {
          const [head, ...body] = block.rows;
          const width = Math.max(...block.rows.map((row) => row.length));
          return (
            <div key={i} className="-mx-1 overflow-x-auto rounded-xl border border-black/[0.08] bg-white/70 dark:border-white/10 dark:bg-white/[0.04]">
              <table className="w-full border-collapse text-left text-[0.92em]">
                <thead>
                  <tr className="bg-[var(--ps-purple)]/10">
                    {Array.from({ length: width }, (_, j) => (
                      <th key={j} scope="col" className="whitespace-nowrap px-3 py-2 font-semibold">
                        {withBold(head[j] ?? '', `${i}-h${j}`)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {body.map((row, r) => (
                    <tr key={r} className="border-t border-black/[0.06] align-top even:bg-black/[0.02] dark:border-white/10 dark:even:bg-white/[0.03]">
                      {Array.from({ length: width }, (_, j) => (
                        <td key={j} className={j === 0 ? 'px-3 py-2 font-medium' : 'px-3 py-2'}>
                          {withBold(row[j] ?? '', `${i}-${r}-${j}`)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        }
        if (block.kind === 'code') {
          return (
            <pre key={i} className="max-h-64 overflow-auto rounded-xl bg-black/[0.05] px-3 py-2 font-mono text-[0.85em] leading-snug whitespace-pre dark:bg-white/[0.06]">
              {block.lines.join('\n')}
            </pre>
          );
        }
        if (block.kind === 'h') {
          const size = block.level <= 2 ? 'text-[1.12em]' : 'text-[1.02em]';
          return (
            <p key={i} role="heading" aria-level={Math.min(block.level + 2, 6)} className={`${size} pt-1 font-bold`}>
              {withBold(block.text, `${i}-h`)}
            </p>
          );
        }
        if (block.kind === 'quote') {
          return (
            <blockquote key={i} className="rounded-xl bg-[var(--ps-green)]/12 px-3.5 py-2.5 italic">
              {block.lines.map((line, j) => (
                <Fragment key={j}>
                  {j > 0 && ' '}
                  {withBold(line, `${i}-q${j}`)}
                </Fragment>
              ))}
            </blockquote>
          );
        }
        if (block.kind === 'ul') {
          return (
            <ul key={i} className="ml-1 space-y-1.5">
              {block.items.map((item, j) => (
                <li key={j} className="flex gap-2">
                  <span aria-hidden className="mt-2 size-1.5 shrink-0 rounded-full bg-indigo-400" />
                  <span>{withBold(item, `${i}-${j}`)}</span>
                </li>
              ))}
            </ul>
          );
        }
        if (block.kind === 'ol') {
          return (
            <ol key={i} className="ml-1 space-y-1.5">
              {block.items.map((item, j) => (
                <li key={j} className="flex gap-2">
                  <span className="mt-px shrink-0 font-mono text-xs text-indigo-400">{j + 1}.</span>
                  <span>{withBold(item, `${i}-${j}`)}</span>
                </li>
              ))}
            </ol>
          );
        }
        return (
          <p key={i}>
            {block.lines.map((line, j) => (
              <Fragment key={j}>
                {j > 0 && ' '}
                {withBold(line, `${i}-${j}`)}
              </Fragment>
            ))}
          </p>
        );
      })}
    </div>
  );
}
