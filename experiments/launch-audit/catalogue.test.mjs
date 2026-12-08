import test from 'node:test';
import assert from 'node:assert/strict';
import {offlineLane, resolve} from './catalogue.mjs';
const a='{"scenario":"scarcity-arena-v1"}';
const s='{"scenario":"session-continuity-v1"}';
const allow = [['scarcity-arena-v1',64512],['session-continuity-v1',172032]];
const fixture = (extra={}) => {
  const events=[];
  return {events, lane:offlineLane({grants:allow, cap:236544,
    journal:e=>{events.push(e);}, ...extra})};
};
test('only two pinned scenario IDs; no request parameters', () => {
  assert.equal(resolve(a).revision,'0f6e38438b43e7e13563bc3320a1c3d5191fbfd7');
  assert.equal(resolve(s).revision,'079a9ae59a91e468983441cf3929dd318de2e9dc');
  assert.throws(()=>{resolve(a).stages.recognition=0},TypeError);
  for (const v of [
    '', null, '[]', '{}', '{"scenario":"../test"}',
    '{"scenario":"scarcity-arena-v1","budget":1}',
    '{"scenario":"scarcity-arena-v1","scenario":"session-continuity-v1"}',
    '{"scenario":"session-continuity-v1","runner":"main"}',
    '{"scenario":"scarcity-arena-v2"}'
  ]) assert.throws(()=>resolve(v));
});
test('both fixed plans share a cap and journal', async () => {
  const f=fixture(), counts=[];
  for(const raw of [a,s]) {
    const result=await f.lane.replay(raw,async use=>{
      assert.equal(f.events.at(-1).case_id,use.case_id);
      assert.equal(f.events.at(-1).status,'started');
    });
    counts.push(result.request_count);
    assert.equal(result.actual_microusd,0);
  }
  assert.deepEqual(counts,[48,128]);
  assert.equal(f.events.length,356);
  assert.equal(new Set(f.events.filter(e=>e.status==='started').map(e=>e.scenario+e.case_id)).size,176);
});
test('over-budget and wrong grant stop before journal or any read',async()=>{
  for (const f of [fixture({cap:64511}), fixture({grants:[['scarcity-arena-v1',64513]]})]) {
    await assert.rejects(f.lane.replay(a, async()=>assert.fail('read before grant')));
    assert.equal(f.events.length,0);
  }
  const f=fixture({cap:236543});
  await f.lane.replay(a);
  await assert.rejects(f.lane.replay(s),/global cap/);
  assert.equal(f.events.filter(e=>e.status==='claimed').length,1);
});
test('simultaneous duplicate accepted once; interruption remains claimed',async()=>{
  const f=fixture();
  const first=f.lane.replay(a,async()=>{throw new Error('fixture stop');});
  const duplicate=f.lane.replay(a);
  const [x,y]=await Promise.allSettled([first,duplicate]);
  assert.equal(x.status,'rejected');
  assert.equal(y.value.status,'already_claimed');
  assert.equal((await f.lane.replay(a)).status,'already_claimed');
  assert.deepEqual(f.events.map(e=>e.status),['claimed','started','stopped']);
});
test('journal failure prevents a simulated read and does not retry',async()=>{
  let reads=0;
  const {lane}=fixture({journal:e=>{if(e.status==='started') throw new Error('fixture journal failure');}});
  await assert.rejects(lane.replay(a,async()=>{reads++;}),/journal failure/);
  assert.equal(reads,0);
  assert.equal((await lane.replay(a)).status,'already_claimed');
});
