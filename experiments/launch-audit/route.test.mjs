import assert from 'node:assert/strict';
import test from 'node:test';
import {classify,catalogue} from './route.mjs';
const id='scarcity-v1',p=catalogue[id], base={codeSha:p.commit};
test('push approval is not environment authorization',()=>{
  let r=classify(id,{...base,pushApproved:true,verifiedExactProtection:true});
  assert.equal(r.code,'verify-or-add-exact-environment-tag'); assert.equal(r.actor,'owner-settings');
});
test('unknown approval never enables a paid launch or a tag mutation',()=>{
  assert.equal(classify(id,{...base,verifiedExactEnvironmentTag:true}).code,'verify-or-add-exact-tag-protection');
  assert.equal(classify(id,{...base,tagSha:'f'.repeat(40),verifiedExactProtection:true}).code,'stop-tag-points-elsewhere');
  assert.throws(()=>classify('__proto__',base),/unknown/);
});
test('protect + allow + exact budget + truly absent tag are all needed',()=>{
  const ready={...base,verifiedExactProtection:true,verifiedExactEnvironmentTag:true,grantMicrousd:p.cap,tagSha:null};
  assert.equal(classify(id,ready).code,'create-exact-tag-once');
  assert.equal(classify(id,{...ready,tagSha:undefined}).code,'verify-remote-tag');
  assert.equal(classify(id,{...ready,grantMicrousd:p.cap+1}).code,'verify-one-time-budget-slot');
  assert.equal(classify(id,{...ready,tagSha:p.commit}).code,'verify-workflow-event');
});
test('running, consumed, and complete paths do not launch again',()=>{
  assert.equal(classify(id,{...base,runStatus:'queued'}).code,'wait-for-result');
  assert.equal(classify(id,{...base,claimed:true}).code,'inspect-journal-no-retry');
  assert.equal(classify(id,{...base,claimed:true,modelResult:true}).code,'complete');
});
