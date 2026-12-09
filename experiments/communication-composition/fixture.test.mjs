import test from 'node:test';
import assert from 'node:assert/strict';
import {fixture,lookup,factor,audit} from './fixture.mjs';

test('all pairs are held out once and each primitive is shown three times per fold', () => {
  const held = [];
  for (let fold=0; fold<4; fold++) {
    const {teach,transfer} = fixture(7,fold);
    assert.equal(teach.length,12);
    assert.equal(transfer.length,4);
    held.push(...transfer.map(row => row.meaning.join(':')));
    for (let axis=0; axis<2; axis++) {
      for (let value=0; value<4; value++) {
        assert.equal(teach.filter(row => row.meaning[axis] === value).length,3);
      }
    }
  }
  assert.equal(new Set(held).size,16);
});

test('same message set and length, no test string in training for either condition', () => {
  for (let seed=1; seed<=32; seed++) for (let fold=0; fold<4; fold++) {
    const {teach,transfer} = fixture(seed,fold);
    const all = [...teach,...transfer];
    const strings = field => all.map(row => row[field].join(' ')).sort();
    assert.deepEqual(strings('compositional'),strings('holistic'));
    assert.equal(new Set(strings('compositional')).size,16);
    for (const field of ['compositional','holistic']) {
      const seen = new Set(teach.map(row => row[field].join(' ')));
      assert.ok(transfer.every(row => row[field].length === 2 && !seen.has(row[field].join(' '))));
    }
  }
});

test('substitution preserves the message multiset, but swaps the decoded actions', () => {
  const {teach,transfer,shuffled} = fixture(3,2);
  const decode = factor(teach);
  assert.deepEqual(transfer.map(r=>r.compositional.join(' ')).sort(),
    shuffled.map(r=>r.compositional.join(' ')).sort());
  for(const [i,row] of shuffled.entries()){
    assert.deepEqual(decode(transfer[i].compositional),row.meaning);
    assert.notDeepEqual(decode(row.compositional),row.meaning);
    assert.deepEqual(decode(row.compositional),
      transfer.find(r => r.compositional.join(' ') === row.compositional.join(' ')).meaning);
  }
});

test('unseen words are rejected by exact lookup rather than read from the answer key', () => {
  const {teach,transfer} = fixture(2,1);
  const receive = lookup(teach,'compositional');
  for(const row of transfer) assert.equal(receive(row.compositional),null);
});

test('no signal and whole-word fallback share the forced-choice floor', () => {
  const s = audit();
  assert.deepEqual(s.no_signal_forced_choice,{correct:128,total:512});
  assert.deepEqual(s.lookup_unseen_forced_choice,s.no_signal_forced_choice);
  assert.equal(s.lookup_unseen_abstain.correct,0);
  assert.equal(s.lookup_unseen_same_messages.correct,0);
});

test('both controls pass recall, only the compositional receiver passes transfer', () => {
  const s = audit();
  assert.deepEqual(s.lookup_seen,{correct:1536,total:1536});
  assert.deepEqual(s.factor_seen,s.lookup_seen);
  assert.deepEqual(s.factor_unseen,{correct:512,total:512});
  assert.deepEqual(s.factor_unseen_wrong_signal,{correct:0,total:512});
});
