import test from 'node:test';
import assert from 'node:assert/strict';
import {build, mockReceiver, score} from './receiver.mjs';

const data = build(2);
const payload = prompt => JSON.parse(prompt.split('\n')[1]);

test('prompt schema excludes all hidden metadata and held-out pairs from demos', () => {
  for (const prompt of data.publicRequests) {
    const p = payload(prompt);
    assert.deepEqual(Object.keys(p), ['demonstrations', 'options', 'received']);
    assert.equal(p.demonstrations.length, 12);
    assert.equal(Object.keys(p.options).length, 4);
    for (const [tokens, pair] of p.demonstrations) {
      assert.ok(tokens.every(t => /^[0-9a-f]{12}$/.test(t)));
      assert.ok(!Object.values(p.options).some(x => String(x) === String(pair)));
      if (p.received) assert.notEqual(String(tokens), String(p.received));
    }
  }
  assert.ok(Object.isFrozen(data.publicRequests) && Object.isFrozen(data.scoringKey[0]));
});

test('withheld signal removes all per-item information and balances key labels', () => {
  const groups = new Map();
  data.scoringKey.forEach((k,i) => {
    if (k.mode !== 'absent') return;
    const g = [k.seed,k.fold,k.mirror].join(':');
    if (!groups.has(g)) groups.set(g, []);
    groups.get(g).push([data.publicRequests[i], k.correct]);
  });
  for (const rows of groups.values()) {
    assert.equal(new Set(rows.map(r => r[0])).size, 1);
    assert.deepEqual(rows.map(r => r[1]).sort(), ['A','B','C','D']);
  }
  assert.equal(score(data.scoringKey, data.publicRequests.map(() => 'A')).absent.target,
               data.scoringKey.filter(k => k.mode === 'absent').length/4);
});

test('substitution uses another held-out signal; mirrors reverse both answer labels', () => {
  for (let i=0; i<data.scoringKey.length; i+=6) {
    const [normal, , alt, mirror, , altMirror] = data.scoringKey.slice(i,i+6);
    const [x,y,z,m] = data.publicRequests.slice(i,i+4).map(payload);
    assert.deepEqual(x.demonstrations, m.demonstrations);
    assert.deepEqual(x.received, m.received);
    assert.deepEqual(Object.values(x.options), Object.values(m.options).reverse());
    assert.deepEqual(x.options, z.options);
    assert.equal(y.received, null);
    assert.notDeepEqual(x.received,z.received);
    assert.notEqual(alt.correct, alt.substituted);
    assert.equal(normal.correct.charCodeAt(0) + mirror.correct.charCodeAt(0), 133);
    assert.equal(alt.substituted.charCodeAt(0) + altMirror.substituted.charCodeAt(0), 133);
  }
});

test('ideal compositional mock follows intervention, not the hidden target', () => {
  const scored = score(data.scoringKey, data.publicRequests.map(mockReceiver));
  assert.equal(scored.intact.target, 64);
  assert.equal(scored.absent.abstain, 64);
  assert.equal(scored.substituted.target, 0);
  assert.equal(scored.substituted.followsOther, 64);
});

test('malformed output and abstention are not wrong alternatives or dropped', () => {
  const r = score(Array.from({length:5},() => ({mode:'substituted',correct:'A',substituted:'D'})),
                  ['D','B','ABSTAIN','answer A','A']).substituted;
  assert.deepEqual(r, {total:5,target:1,followsOther:1,other:1,abstain:1,invalid:1});
  assert.throws(() => score(data.scoringKey, []), /count mismatch/);
});
