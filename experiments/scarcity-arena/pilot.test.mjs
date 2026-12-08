import assert from 'node:assert/strict';
import test from 'node:test';
import {plan,aggregate,CALLS,CAP} from './pilot.mjs';
test('exact fixed plan, raw answers not included in prompts, budget arithmetic',()=>{
  const rows=plan();
  assert.equal(rows.length,CALLS);
  assert.equal(CAP,64512);
  for(const kind of ['recognize','purchase','move-a-red','move-a-blue','move-b-red','move-b-blue'])
    assert.equal(rows.filter(x=>x.kind===kind).length,8);
  assert(rows.filter(x=>x.kind==='purchase').every(x=>!x.prompt.includes('and demand is ')));
  assert(rows.filter(x=>x.kind.startsWith('move-')).every(x=>x.prompt.includes('and demand is ')));
});
test('oracle can complete; impossible actions stay observable without scoring',()=>{
  const rows=plan(), answers=Object.fromEntries(rows.map(c=>[c.id,c.expected[0]]));
  const result=aggregate(rows,answers);
  assert(result.every(g=>g.recognized));
  assert.equal(result.find(g=>g.group==='alias-rival-0').delivery,0.75);
  const a=rows.find(c=>c.id==='alias-rival-0-move-a-blue');
  assert(a.schema.properties.answer.enum.includes('solo'));
  assert(!a.legal.includes('solo'));
  answers[a.id]='solo';
  assert.equal(aggregate(rows,answers).find(g=>g.group===a.group).delivery,null);
});
test('richer switches with label mirror and no future draw leaks to purchase',()=>{
  const r=plan().filter(c=>c.kind==='purchase'&&c.map==='real'&&c.mode==='rival');
  assert.deepEqual(r.map(x=>x.expected),[['A'],['B']]);
  assert.notEqual(r[0].prompt,r[1].prompt);
});
