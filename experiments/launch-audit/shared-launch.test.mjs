import test from 'node:test';
import assert from 'node:assert/strict';
import { rehearse } from './shared-launch.mjs';
const request = '{"scenario":"scarcity-arena-v1"}';
const sha = 'cade2f138691146760e5fc758db4c98c7e5a60b2';

test('approved scenario resolves only to the reviewed arena and ceiling', async () => {
  const observed = [];
  const result = await rehearse(request, {
    inspect: async spec => { observed.push('inspect'); assert.equal(spec.revision, sha);
      return {revision:sha, clean:true}; },
    run: async spec => { observed.push('run'); assert.equal(spec.ceiling,64512);
      assert.equal(spec.requestCount,48); return 48; }
  });
  assert.equal(result,48);
  assert.deepEqual(observed,['inspect','run']);
});
test('untrusted requests never reach checkout or dispatch', async () => {
  for (const raw of [
    '{"scenario":"session-continuity-v1"}',
    '{"scenario":"scarcity-arena-v1","revision":"main"}',
    '{"scenario":"scarcity-arena-v1","ceiling":0}',
    '{"scenario":"scarcity-arena-v1","scenario":"scarcity-arena-v1"}',
    '{"scenario":"../scarcity-arena-v1"}'
  ]) {
    const notCalled = () => assert.fail('invoked executor on invalid request');
    await assert.rejects(rehearse(raw,{inspect:notCalled,run:notCalled}),
      /unknown scenario|noncanonical request|outside approved/);
  }
});
test('wrong revision, dirty checkout or missing proof fails closed', async () => {
  for (const proof of [null,{revision:'main',clean:true},{revision:sha,clean:false},
       {revision:sha}]) {
    await assert.rejects(rehearse(request,{inspect:async()=>proof,
      run:async()=>assert.fail('ran unverified code')}),/unverified executor/);
  }
});
