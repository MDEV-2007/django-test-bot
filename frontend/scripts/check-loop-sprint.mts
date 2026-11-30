// Self-check for src/lib/loopSprint.ts. Run: node scripts/check-loop-sprint.mts
import assert from 'node:assert/strict';

import { queueRevenge, sprintProgress, type SprintItem } from '../src/lib/loopSprint.ts';

const originals: SprintItem[] = Array.from({ length: 12 }, (_, i) => ({ id: i + 1 }));
const rev = (q: SprintItem): SprintItem => ({ ...q, isRevenge: true });

// Worst case: every answer wrong, including every revenge copy. Walk the queue like the controller.
let list = originals;
let answeredOriginals = 0;
for (let i = 0; i < list.length; i++) {
  const q = list[i];
  if (!q.isRevenge) answeredOriginals++;
  list = queueRevenge(list, i, q, rev(q));
  assert.ok(list.length <= 24, 'queue stays bounded');
}
assert.equal(answeredOriginals, 12, 'every original question is reached');
assert.equal(list.filter((q) => q.isRevenge).length, 12, 'one revenge copy per question');

// A revenge copy is placed 3 positions later and never duplicated.
const once = queueRevenge(originals, 0, originals[0], rev(originals[0]));
assert.deepEqual(once.map((q) => q.id).slice(0, 5), [1, 2, 3, 1, 4]);
assert.equal(queueRevenge(once, 0, originals[0], rev(originals[0])), once);
assert.equal(queueRevenge(once, 3, once[3], rev(once[3])), once);

// Near the end the copy is appended.
assert.equal(queueRevenge(originals, 11, originals[11], rev(originals[11])).at(-1)?.id, 12);

// Progress counts original questions only.
assert.deepEqual(sprintProgress(once, 0), { position: 1, total: 12 });
assert.deepEqual(sprintProgress(once, 3), { position: 3, total: 12 });
assert.deepEqual(sprintProgress(once, 4), { position: 4, total: 12 });
assert.deepEqual(sprintProgress(once, 12), { position: 12, total: 12 });

console.log('loopSprint: ok');
