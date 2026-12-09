'use client';

import { useEffect } from 'react';
import { useLanguageStore } from '@/lib/transliterate';
import { useAuthStore } from '@/lib/auth-store';
import { ILM_ALPHABET_ROLLOUT, ilmAlphabetConvert, isAlphabetEnabled } from '@/lib/ilm-alphabet';

/* IlmIldizi yozuvini taqdim qatlamida qo'llaydi. Faqat quyidagi shartlar bajarilganda ishlaydi:
   - NEXT_PUBLIC_ILM_ALPHABET_ROLLOUT yoqilgan va foydalanuvchi rollout guruhiga kiradi;
   - joriy rejim Lotin (Kirill rejimi ScriptDomSync orqali ishlayveradi);
   - matn `data-alphabet-surface="ilm"` ichida (hozircha: landing va talaba dashboard).
   Flag o'chirilsa yoki rejim o'zgarsa, barcha o'zgartirilgan matnlar asl holiga qaytariladi. */

const SURFACE = '[data-alphabet-surface="ilm"]';
const SKIP_TAGS = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'CODE', 'PRE', 'TEXTAREA', 'INPUT', 'SELECT', 'OPTION', 'SVG', 'MATH']);

type Rec = { orig: string; out: string };
const textRecs = new WeakMap<Text, Rec>();
const placeholderRecs = new WeakMap<Element, Rec>();
const touchedText = new Set<Text>();
const touchedPh = new Set<Element>();

function inSurface(node: Node): boolean {
  const el = node.nodeType === Node.ELEMENT_NODE ? (node as Element) : node.parentElement;
  return !!el?.closest(SURFACE);
}

function isExcluded(el: Element | null): boolean {
  for (let e = el; e; e = e.parentElement) {
    if (SKIP_TAGS.has(e.tagName.toUpperCase())) return true;
    if (e.hasAttribute('data-no-translit') || e.getAttribute('translate') === 'no') return true;
    if ((e as HTMLElement).isContentEditable) return true;
  }
  return false;
}

function convertText(node: Text) {
  if (!inSurface(node) || isExcluded(node.parentElement)) return;
  const current = node.nodeValue ?? '';
  const rec = textRecs.get(node);
  if (rec && current === rec.out) return; // o'zimiz qo'ygan qiymat
  const out = ilmAlphabetConvert(current);
  if (out === current) {
    textRecs.delete(node);
    return;
  }
  textRecs.set(node, { orig: current, out });
  touchedText.add(node);
  node.nodeValue = out;
}

function convertPlaceholder(el: Element) {
  if (!inSurface(el) || isExcluded(el.parentElement)) return;
  const current = el.getAttribute('placeholder') ?? '';
  const rec = placeholderRecs.get(el);
  if (rec && current === rec.out) return;
  const out = ilmAlphabetConvert(current);
  if (out === current) return;
  placeholderRecs.set(el, { orig: current, out });
  touchedPh.add(el);
  el.setAttribute('placeholder', out);
}

function walk(root: Node) {
  if (root.nodeType === Node.TEXT_NODE) {
    convertText(root as Text);
    return;
  }
  if (root.nodeType !== Node.ELEMENT_NODE) return;
  const el = root as Element;
  if (isExcluded(el)) return;
  if (el.hasAttribute('placeholder')) convertPlaceholder(el);
  el.querySelectorAll('[placeholder]').forEach(convertPlaceholder);
  const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  const nodes: Text[] = [];
  for (let n = tw.nextNode(); n; n = tw.nextNode()) nodes.push(n as Text);
  nodes.forEach(convertText);
}

function restoreAll() {
  touchedText.forEach((node) => {
    const rec = textRecs.get(node);
    if (rec && node.nodeValue === rec.out) node.nodeValue = rec.orig;
    textRecs.delete(node);
  });
  touchedText.clear();
  touchedPh.forEach((el) => {
    const rec = placeholderRecs.get(el);
    if (rec && el.getAttribute('placeholder') === rec.out) el.setAttribute('placeholder', rec.orig);
    placeholderRecs.delete(el);
  });
  touchedPh.clear();
}

export default function IlmAlphabetSync() {
  const script = useLanguageStore((s) => s.script);
  const user = useAuthStore((s) => s.user);
  const enabled = isAlphabetEnabled(
    ILM_ALPHABET_ROLLOUT,
    user ? { id: user.id, isAdmin: user.role === 'superadmin' } : null,
  );

  useEffect(() => {
    if (!enabled || script !== 'latin') return;

    let applying = false;
    const run = (fn: () => void) => {
      applying = true;
      try { fn(); } finally { applying = false; }
    };

    run(() => document.querySelectorAll(SURFACE).forEach(walk));

    const observer = new MutationObserver((mutations) => {
      if (applying) return;
      run(() => {
        for (const m of mutations) {
          if (m.type === 'characterData') convertText(m.target as Text);
          else if (m.type === 'attributes') convertPlaceholder(m.target as Element);
          else m.addedNodes.forEach(walk);
        }
      });
    });
    observer.observe(document.body, {
      subtree: true,
      childList: true,
      characterData: true,
      attributes: true,
      attributeFilter: ['placeholder'],
    });

    return () => {
      observer.disconnect();
      restoreAll();
    };
  }, [script, enabled]);

  return null;
}
