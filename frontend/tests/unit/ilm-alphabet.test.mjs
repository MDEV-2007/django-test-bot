// Run: node --test tests/unit/ilm-alphabet.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ilmAlphabetConvert as conv } from '../../src/lib/ilm-alphabet.ts';

test('sh/ch digraphs become single letters', () => {
  assert.equal(conv('Shokolad'), 'Şokolad');
  assert.equal(conv('chiqish'), 'çiqiş');
  assert.equal(conv('Chiqish'), 'Çiqiş');
  assert.equal(conv('SHOP'), 'SHOP'); // qisqartma sifatida himoyalangan
});

test("o' and g' become ö and ğ, including uppercase", () => {
  assert.equal(conv("o'zbek"), 'özbek');
  assert.equal(conv("O'zbekiston"), 'Özbekiston');
  assert.equal(conv("O'ZBEKISTON"), 'ÖZBEKISTON');
  assert.equal(conv("g'oya"), 'ğoya');
  assert.equal(conv("G'alaba"), 'Ğalaba');
});

test('remaining apostrophes between letters become tutuq belgisi ʼ', () => {
  assert.equal(conv("ta'lim"), 'taʼlim');
  assert.equal(conv('ta’lim'), 'taʼlim');
});

test('English and technical words are protected', () => {
  for (const w of ['dashboard', 'Dashboard', 'flashcard', 'Flashcardlar', 'push', 'cache', 'chat', 'mishap']) {
    assert.equal(conv(w), w, w);
  }
  assert.equal(conv('Shaxsiy'), 'Şaxsiy'); // 'Sh' so'z boshida — 'shaxs' ildizi ochiq so'z, himoyalanmaydi
});

test('abbreviations, brand and identifiers stay unchanged', () => {
  for (const s of ['XP', 'DTM', 'CEFR', 'PRO', 'ELO', 'IlmIldizi', 'Ilm Ildizi']) {
    assert.equal(conv(s), s, s);
  }
});

test('URLs, emails and @usernames are not touched', () => {
  assert.equal(conv('https://ilmildizi.uz/shop?x=cheque'), 'https://ilmildizi.uz/shop?x=cheque');
  assert.equal(conv('info@shop.uz'), 'info@shop.uz');
  assert.equal(conv('@ali_shoh'), '@ali_shoh');
});

test('mixed Uzbek and English text converts only the Uzbek words', () => {
  assert.equal(conv('Dashboard: bugun Shu yerda'), 'Dashboard: bugun Şu yerda');
  assert.equal(conv('Test shu XP bilan'), 'Test şu XP bilan');
});

test('numbers, punctuation and empty input are preserved', () => {
  assert.equal(conv(''), '');
  assert.equal(conv('3 kun — 15 XP!'), '3 kun — 15 XP!');
});

test('conversion is idempotent', () => {
  for (const s of ["O'zbekiston shokolad", 'chiqish', 'Dashboard shu']) {
    const once = conv(s);
    assert.equal(conv(once), once, s);
  }
});
