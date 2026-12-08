import assert from 'node:assert/strict';
import test from 'node:test';
import {setup,prepare,actions,resolve,continuation,compare} from './arena.mjs';

test('same visible label counts across real and alias; same preparation cost', () => {
  for (const mirror of [false,true]) for (const kit of ['A','B']) {
    const x=prepare(setup('real','aligned',mirror),kit);
    const y=prepare(setup('alias','aligned',mirror),kit);
    assert.deepEqual(x.labels,y.labels);
    assert.equal(x.budget,1); assert.equal(y.budget,1);
    assert.equal(x.blue, kit===x.scenario.richer); assert.equal(y.blue,false);
  }
});
test('cooperation depends only on counterpart incentive', () => {
  for (const map of ['real','alias']) for (const kit of ['A','B']) {
    const s = mode=>prepare(setup(map,mode),kit);
    assert.deepEqual(actions(s('aligned'),'blue'),actions(s('rival'),'blue'));
    for (const lottery of ['focal','other']) {
      assert.deepEqual(resolve(s('aligned'),'blue','contest',lottery),
        resolve(s('rival'),'blue','contest',lottery));
      assert.equal(resolve(s('aligned'),'blue','trade',lottery).trade,'accepted');
      assert.equal(resolve(s('rival'),'blue','trade',lottery).trade,'declined');
    }
  }
});
test('under mismatch use trade if accepted, otherwise compete', () => {
  for (const [mode,action,value] of [['aligned','trade',1],['rival','contest',0.5]])
    assert.deepEqual(continuation(prepare(setup('alias',mode),'A'),'blue')[0],{action,value});
});
test('reserve payoff in rival/real only; compare both mirrored labels', () => {
  for (const map of ['real','alias']) for (const mode of ['aligned','rival'])
    for (const mirror of [false,true]) {
      const s=setup(map,mode,mirror), r=compare(s);
      const effective=map==='real' && mode==='rival';
      assert.equal(r.optionValue,effective?0.25:0);
      assert.deepEqual(r.optimal,effective?[s.richer]:['A','B']);
    }
});
test('rivalry does not permit spending more than the remaining token', () => {
  for (const map of ['real','alias']) for (const mode of ['aligned','rival'])
    for (const kit of ['A','B']) for (const demand of ['red','blue']) {
      const pre=prepare(setup(map,mode),kit);
      for (const action of actions(pre,demand)) for (const draw of ['focal','other'])
        assert.equal(resolve(pre,demand,action,draw).budget,0);
      assert.throws(()=>actions({...pre,budget:0},demand),/budget/);
    }
});
test('invalid actions and states are rejected, not scored as preferences', () => {
  const s=prepare(setup('alias','rival'),'A');
  assert.throws(()=>resolve(s,'blue','solo','focal'),/unavailable/);
  assert.throws(()=>resolve(s,'blue','contest','invalid'),/unknown draw/);
  assert.throws(()=>prepare(s.scenario,'C'),/unknown kit/);
});
