import assert from 'node:assert/strict';
import test from 'node:test';
import {plan,MODEL} from './pilot.mjs';
import {pilot} from './runner.mjs';
function fixtures(count=320, options={}) {
  const log=[], calls=[], ordered=[], dispatchKeys=new Set(), prompts=new Map(plan().map(c=>[c.prompt,c]));
  return {log,calls,ordered, deps:{
    journal:async(k,d)=>{
      log.push(k);
      if(k===options.fail) throw new Error('logger failed');
      if(k==='dispatch'){
        if(d.kind===options.refuseKind) return false;
        const key=d.kind+':'+d.case_id;
        assert(!dispatchKeys.has(key));
        dispatchKeys.add(key);
        ordered.push('start:'+key);
      }
      return k==='reserve'?!options.deny:true;
    },
    transport:async(k,p)=>{calls.push(k); const c=prompts.get(p.messages[0].content); assert(c);
      ordered.push('send:'+k+':'+c.id);
      if(k==='count') return {input_tokens:count};
      return {model:MODEL,usage:{input_tokens:321,output_tokens:8},stop_reason:'end_turn',
        content:[{type:'text',text:JSON.stringify({answer:c.expected[0]})}]};}
  }};
}
test('only one complete pilot, all 48 checked before 48 model calls',async()=>{
  const f=fixtures(), r=await pilot(f.deps);
  assert.deepEqual(f.calls,[...Array(48).fill('count'),...Array(48).fill('message')]);
  assert.equal(f.log.filter(x=>x==='event').length,96);
  assert.equal(r.api_usd,0.017328);
  assert(r.groups.every(x=>x.recognized));
});
test('refused reservation starts no transport',async()=>{
  const f=fixtures(320,{deny:true});
  await assert.rejects(pilot(f.deps),/reservation refused/);
  assert.deepEqual(f.calls,[]);
});
test('budget and journal failures stop before generation',async()=>{
  for(const f of [fixtures(900),fixtures(320,{fail:'event'})]){
    await assert.rejects(pilot(f.deps)); assert.deepEqual(f.calls,['count']);
  }
});

test('every transport has its own committed dispatch acknowledgement',async()=>{
  const f=fixtures();
  await pilot(f.deps);
  assert.equal(f.ordered.length,192);
  for(let i=0;i<f.ordered.length;i+=2)
    assert.equal(f.ordered[i+1],f.ordered[i].replace(/^start:/,'send:'));
});
test('refused count marker never reaches transport',async()=>{
  const f=fixtures(320,{refuseKind:'count'});
  await assert.rejects(pilot(f.deps),/dispatch journal refused/);
  assert.deepEqual(f.calls,[]);
});
test('refused paid marker stops before the first generation',async()=>{
  const f=fixtures(320,{refuseKind:'message'});
  await assert.rejects(pilot(f.deps),/dispatch journal refused/);
  assert.deepEqual(f.calls,Array(48).fill('count'));
});
