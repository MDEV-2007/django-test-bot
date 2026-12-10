// Run: node --test tests/unit/live-search.test.mjs
// Regressiya: jonli raqib topilmasa qidiruv ekrani qotib qolmasligi, Ghost'ga o'tishi kerak.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { watchLiveSearch } from '../../src/lib/live-search.ts';

function fakeSocket() {
  const s = { closed: 0, onmessage: null, onclose: null, onerror: null };
  s.close = () => { s.closed += 1; s.onclose?.(); };
  return s;
}

test('raqib topilmasa vaqt tugaganda ghost fallback', async () => {
  const s = fakeSocket();
  let fallbacks = 0;
  watchLiveSearch(s, () => assert.fail('event kutilmagan'), () => { fallbacks += 1; }, 20);
  await new Promise((r) => setTimeout(r, 50));
  assert.equal(fallbacks, 1);
  assert.ok(s.closed >= 1);
});

test('socket uzilsa darhol ghost fallback, bir marta', () => {
  const s = fakeSocket();
  let fallbacks = 0;
  watchLiveSearch(s, () => {}, () => { fallbacks += 1; }, 10_000);
  s.onerror();
  s.onclose();
  assert.equal(fallbacks, 1);
});

test('matched kelsa fallback chaqirilmaydi', async () => {
  const s = fakeSocket();
  const events = [];
  let fallbacks = 0;
  watchLiveSearch(s, (d) => events.push(d.event), () => { fallbacks += 1; }, 20);
  s.onmessage({ data: JSON.stringify({ event: 'matched', battle_id: 1 }) });
  await new Promise((r) => setTimeout(r, 50));
  assert.deepEqual(events, ['matched']);
  assert.equal(fallbacks, 0);
});

test('bekor qilish fallback chaqirmaydi', async () => {
  const s = fakeSocket();
  let fallbacks = 0;
  const cancel = watchLiveSearch(s, () => {}, () => { fallbacks += 1; }, 20);
  cancel();
  await new Promise((r) => setTimeout(r, 50));
  assert.equal(fallbacks, 0);
});
