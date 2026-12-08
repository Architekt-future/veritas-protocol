import assert from 'node:assert/strict';
import test from 'node:test';
import {plan,MODEL} from './pilot.mjs';
import {pilot} from './runner.mjs';
function fixtures(count=320, options={}) {
  const log=[], calls=[], prompts=new Map(plan().map(c=>[c.prompt,c]));
  return {log,calls, deps:{
    journal:async(k,d)=>{log.push(k); if(k===options.fail) throw new Error('logger failed'); return k==='reserve'?!options.deny:true;},
    transport:async(k,p)=>{calls.push(k); const c=prompts.get(p.messages[0].content); assert(c);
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
