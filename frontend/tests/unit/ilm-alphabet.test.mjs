// Run: node --test tests/unit/ilm-alphabet.test.mjs   (Node 22.6+ TypeScript'ni o'zi o'qiydi)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  ilmAlphabetConvert as conv,
  namesToKeep,
  isAlphabetEnabled,
  userBucket,
  parseRollout,
  isIlmPath,
  isExcluded,
  createIlmDomSession,
} from '../../src/lib/ilm-alphabet.ts';

test('1. sh -> ş', () => {
  assert.equal(conv('Shaxsiy'), 'Şaxsiy');
  assert.equal(conv('ishlash'), 'işlaş');
  assert.equal(conv('mashhur'), 'maşhur');
});

test('2. ch -> ç', () => {
  assert.equal(conv('chiqish'), 'çiqiş');
  assert.equal(conv('Chiqish'), 'Çiqiş');
  assert.equal(conv('kuch'), 'kuç');
});

test("3. g' -> ğ (barcha tutuq variantlari)", () => {
  for (const a of ["'", 'ʻ', '‘', '`', '’', 'ʼ']) {
    assert.equal(conv(`g${a}oya`), 'ğoya', a);
    assert.equal(conv(`G${a}alaba`), 'Ğalaba', a);
  }
});

test("4. o' -> ö (barcha tutuq variantlari)", () => {
  for (const a of ["'", 'ʻ', '‘', '`', '’', 'ʼ']) {
    assert.equal(conv(`o${a}zbek`), 'özbek', a);
    assert.equal(conv(`O${a}zbekiston`), 'Özbekiston', a);
  }
  assert.equal(conv("Do'kon"), 'Dökon');
});

test('5. Katta harflar: SH/CH/O‘/G‘', () => {
  assert.equal(conv('SHAHAR'), 'ŞAHAR');
  assert.equal(conv('CHEGARA'), 'ÇEGARA');
  assert.equal(conv("O'ZBEKISTON"), 'ÖZBEKISTON');
  assert.equal(conv("TOG'"), 'TOG\''); // so'z oxiridagi tutuq — keyingi harf yo'q, tegilmaydi
  assert.equal(conv("G'ALABA"), 'ĞALABA');
  assert.equal(conv('DTM va CEFR'), 'DTM va CEFR'); // qisqartmalar himoyalangan
});

test('6. Aralash katta-kichik harflar', () => {
  assert.equal(conv('Shoshilinch Chora'), 'Şoşilinç Çora');
  assert.equal(conv("O'qish va G'alaba"), 'Öqiş va Ğalaba');
  assert.equal(conv('IlmIldizi'), 'IlmIldizi');
  assert.equal(conv('ChatGPT'), 'ChatGPT'); // CamelCase — texnik nom
});

test('7. Qolgan tutuq belgisi -> ʼ', () => {
  for (const a of ["'", '’', '`', 'ʻ']) assert.equal(conv(`ta${a}lim`), 'taʼlim', a);
  assert.equal(conv("ma'no"), 'maʼno');
  assert.equal(conv("'Salom'"), "'Salom'"); // qo'shtirnoq vazifasidagi belgi — tegilmaydi
});

test('8. Inglizcha so‘zlar himoyasi', () => {
  for (const w of [
    'mishap', 'school', 'challenge', 'Challenge', 'teacher', 'English', 'fresh', 'search', 'dashboard',
    'Flashcardlar', 'push', 'cache', 'chat', 'shop', 'SHOP', 'watch', 'which', 'check', 'technology', 'speech',
  ]) {
    assert.equal(conv(w), w, w);
  }
  assert.equal(conv('Premium obuna bilan ishlash'), 'Premium obuna bilan işlaş');
});

test('9. Ismlar himoyasi (keep ro‘yxati)', () => {
  const keep = namesToKeep('Shohruh', 'Chorshanbiyev', 'shoh_2007');
  assert.equal(conv('Salom, Shohruh Chorshanbiyev!', { keep }), 'Salom, Shohruh Chorshanbiyev!');
  assert.equal(conv('SHOHRUH', { keep }), 'SHOHRUH');
  assert.equal(conv('Shohruh bugun ishladi', { keep }), 'Shohruh bugun işladi');
  assert.equal(conv('Shohruh'), 'Şohruh'); // keep'siz — shuning uchun DOM'da data-no-translit kerak
});

test('10. URL, e-pochta, @username, API yo‘li himoyasi', () => {
  assert.equal(conv('Batafsil: https://ilmildizi.uz/shop/chat ni oching'), 'Batafsil: https://ilmildizi.uz/shop/chat ni oçing');
  assert.equal(conv('Yozing: shohruh.cho@mail.uz'), 'Yozing: shohruh.cho@mail.uz');
  assert.equal(conv('@shoh_chempion ishtirok etdi'), '@shoh_chempion iştirok etdi');
  assert.equal(conv('so‘rov /api/shop/check/ ga'), 'sörov /api/shop/check/ ga');
  assert.equal(conv('Kirish/Chiqish'), 'Kiriş/Çiqiş'); // bitta / — yo'l emas
  assert.equal(conv('2 ta savol, 30% chegirma'), '2 ta savol, 30% çegirma');
});

test('14. Idempotentlik: qayta konvertatsiya o‘zgartirmaydi', () => {
  const samples = [
    "O'zbekiston g'alaba qozondi, shahar chiroyli, ta'lim",
    "SHAHAR, CHEGARA, O'ZBEK",
    'Şaxsiy Çiqiş Özbek Ğalaba taʼlim',
  ];
  for (const s of samples) {
    const once = conv(s);
    assert.equal(conv(once), once, s);
  }
  assert.equal(conv('Şaxsiy Çiqiş Özbek Ğalaba taʼlim'), 'Şaxsiy Çiqiş Özbek Ğalaba taʼlim');
});

test('15. Rollout: bosqichlar, barqaror bucket, default off', () => {
  assert.equal(parseRollout(undefined), 'off');
  assert.equal(parseRollout('  50 '), '50');
  assert.equal(parseRollout('75'), 'off');
  for (const id of [1, 42, 9999, 'abc']) assert.equal(userBucket(id), userBucket(id));
  const student = { id: 7, isAdmin: false };
  const admin = { id: 7, isAdmin: true };
  assert.equal(isAlphabetEnabled('off', admin), false);
  assert.equal(isAlphabetEnabled('admin', student), false);
  assert.equal(isAlphabetEnabled('admin', admin), true);
  assert.equal(isAlphabetEnabled('10', null), false);
  assert.equal(isAlphabetEnabled('100', null), true);
  // Ichma-ich: 10% dagilar 50% da ham yoqilgan bo'lib qoladi
  for (let id = 1; id <= 500; id++) {
    const u = { id, isAdmin: false };
    if (isAlphabetEnabled('10', u)) assert.equal(isAlphabetEnabled('50', u), true);
  }
  const share = Array.from({ length: 2000 }, (_, i) => isAlphabetEnabled('50', { id: i + 1, isAdmin: false })).filter(Boolean).length;
  assert.ok(share > 850 && share < 1150, `50% ~ ${share}/2000`);
});

test('Sahifa doirasi: admin/teacher panellari chetda', () => {
  for (const p of ['/', '/dashboard', '/tests/5/feedback', '/feed', '/premium', '/u/3', '/panelist']) assert.equal(isIlmPath(p), true, p);
  for (const p of ['/panel', '/panel/users', '/teacher', '/teacher/classes', '/ads-manager/x']) assert.equal(isIlmPath(p), false, p);
});

/* ── DOM qatlami: soxta element/tugunlar bilan (Node'da DOM yo'q) ── */
function el(tagName, attrs = {}, parent = null) {
  const a = { ...attrs };
  return {
    tagName, parentElement: parent, isContentEditable: false,
    hasAttribute: (n) => n in a, getAttribute: (n) => (n in a ? a[n] : null), setAttribute: (n, v) => { a[n] = v; },
  };
}
const textNode = (value, parent) => ({ nodeValue: value, parentElement: parent });

test('11. HTML elementlar himoyasi (code, pre, input, textarea, contenteditable)', () => {
  const body = el('BODY');
  for (const tag of ['CODE', 'PRE', 'TEXTAREA', 'SCRIPT', 'KBD']) assert.equal(isExcluded(el('SPAN', {}, el(tag, {}, body))), true, tag);
  const editable = el('DIV', {}, body);
  editable.isContentEditable = true;
  assert.equal(isExcluded(el('P', {}, editable)), true);
  assert.equal(isExcluded(el('P', {}, body)), false);
  const s = createIlmDomSession();
  const n = textNode('chiqish()', el('CODE', {}, body));
  s.text(n);
  assert.equal(n.nodeValue, 'chiqish()');
});

test('12. data-no-translit va translate="no"', () => {
  const body = el('BODY');
  const s = createIlmDomSession();
  const name = textNode('Shohruh', el('SPAN', {}, el('DIV', { 'data-no-translit': '' }, body)));
  const label = textNode('Shaxsiy kabinet', el('SPAN', {}, body));
  const brand = textNode('Chorsu', el('SPAN', { translate: 'no' }, body));
  [name, label, brand].forEach(s.text);
  assert.equal(name.nodeValue, 'Shohruh');
  assert.equal(brand.nodeValue, 'Chorsu');
  assert.equal(label.nodeValue, 'Şaxsiy kabinet');
  const input = el('INPUT', { placeholder: "Ismingizni kiriting, o'qituvchi" }, body);
  s.attr(input, 'placeholder');
  assert.equal(input.getAttribute('placeholder'), 'Ismingizni kiriting, öqituvçi');
  const noAttr = el('BUTTON', { 'aria-label': 'Shohruh', 'data-no-translit': '' }, body);
  s.attr(noAttr, 'aria-label');
  assert.equal(noAttr.getAttribute('aria-label'), 'Shohruh');
});

test('13. Dinamik kontent: React yangilasa qayta o‘giriladi, o‘zimiz qo‘ygan qiymat qayta ishlanmaydi, restore', () => {
  const body = el('BODY');
  const s = createIlmDomSession();
  const n = textNode("O'qish", el('P', {}, body));
  s.text(n);
  assert.equal(n.nodeValue, 'Öqiş');
  s.text(n); // MutationObserver o'z o'zgarishimizni qaytarsa
  assert.equal(n.nodeValue, 'Öqiş');
  assert.equal(s.size(), 1);
  n.nodeValue = 'Chiqish'; // React yangi matn qo'ydi
  s.text(n);
  assert.equal(n.nodeValue, 'Çiqiş');
  const title = el('DIV', { title: 'Tushuntirish' }, body);
  s.attr(title, 'title');
  assert.equal(title.getAttribute('title'), 'Tuşuntiriş');
  s.restore(); // flag yoki rejim o'chdi
  assert.equal(n.nodeValue, 'Chiqish');
  assert.equal(title.getAttribute('title'), 'Tushuntirish');
  assert.equal(s.size(), 0);
});
