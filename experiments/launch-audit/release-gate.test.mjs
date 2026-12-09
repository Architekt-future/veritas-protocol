import assert from 'node:assert/strict';
import test from 'node:test';
import {generateKeyPairSync,sign} from 'node:crypto';
import {guardedRehearsal} from './release-gate.mjs';

const key=()=>generateKeyPairSync('ed25519');
const controller='a'.repeat(40);
const arena='cade2f138691146760e5fc758db4c98c7e5a60b2';
const raw='{"scenario":"scarcity-arena-v1"}';
function build({changes={}, hostChanges={}, differentSigner=false, now=10, revoked=false}={}){
  const pair=key();
  const trust={
    reviewerPublicKey:pair.publicKey.export({type:'spki',format:'pem'}),
    repository:'Architekt-future/veritas-protocol',ref:'refs/tags/rehearsal-only',
    environment:'test-only',revokedControllers:new Set(revoked?[controller]:[])
  };
  const host={repository:trust.repository,ref:trust.ref,environment:trust.environment,
    controller,protected:true,...hostChanges};
  const document=JSON.stringify({schema:1,repository:trust.repository,ref:trust.ref,
    environment:trust.environment,controller,arena,scenario:'scarcity-arena-v1',
    ceiling:64512,expiresAt:100,...changes});
  const signature=sign(null,Buffer.from(document),differentSigner?key().privateKey:pair.privateKey)
    .toString('base64url');
  const calls=[];
  const opts={trust,now,review:{document,signature},
    observe:async()=>{calls.push('observe');return host;},
    inspect:async()=>{calls.push('inspect');return {revision:arena,clean:true};},
    run:async()=>{calls.push('run');return 48;}};
  return {opts,calls};
}
test('exact valid review and protected identity admit the pinned arena',async()=>{
  const {opts,calls}=build();
  assert.equal(await guardedRehearsal(raw,opts),48);
  assert.deepEqual(calls,['observe','inspect','run']);
});
test('green tests cannot substitute for the independent review',async()=>{
  const {opts,calls}=build({differentSigner:true});
  await assert.rejects(guardedRehearsal(raw,opts),/independent review/);
  assert.deepEqual(calls,[]);
});
test('modified ceilings and tampered review are rejected before execution',async()=>{
  for(const plan of [build({changes:{ceiling:64513}}),build()]){
    if(plan.opts.review.document.includes('64512'))
      plan.opts.review.document=plan.opts.review.document.replace('64512','64513');
    await assert.rejects(guardedRehearsal(raw,plan.opts),/review/);
    assert.deepEqual(plan.calls,[]);
  }
});
test('expired or revoked attestation is rejected',async()=>{
  for(const options of [{now:100},{revoked:true}]){
    const {opts,calls}=build(options);
    await assert.rejects(guardedRehearsal(raw,opts),/does not authorize/);
    assert.deepEqual(calls,[]);
  }
});
test('wrong commit, environment, ref or lack of protection is rejected',async()=>{
  for(const hostChanges of [{ref:'refs/heads/main'},{controller:'b'.repeat(40)},
      {environment:'wrong'},{protected:false}]){
    const {opts,calls}=build({hostChanges});
    await assert.rejects(guardedRehearsal(raw,opts),/identity not verified/);
    assert.deepEqual(calls,['observe']);
  }
});
test('review does not allow fetching altered arena or paused scenario',async()=>{
  for(const [changes,request] of [[{arena:'b'.repeat(40)},raw],
      [{},'{"scenario":"session-continuity-v1"}']]){
    const {opts,calls}=build({changes});
    await assert.rejects(guardedRehearsal(request,opts),/does not cover|outside approved/);
    assert.deepEqual(calls,['observe']);
  }
});
