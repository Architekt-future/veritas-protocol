import { resolve } from './catalogue.mjs';

// This admission contract is for the credential-free release rehearsal.
// The reviewed executor owns this map; requests cannot name a module or ref.
const approved = Object.freeze({
  'scarcity-arena-v1': Object.freeze({
    revision: 'cade2f138691146760e5fc758db4c98c7e5a60b2',
    ceiling: 64512,
    requestCount: 48
  })
});

export async function rehearse(raw, {inspect, run}) {
  const request = resolve(raw);
  if (!Object.hasOwn(approved, request.scenario))
    throw new Error('scenario outside approved rehearsal scope');
  const spec = Object.freeze({scenario: request.scenario, ...approved[request.scenario]});
  if (request.ceiling !== spec.ceiling || request.requestCount !== spec.requestCount)
    throw new Error('catalogue and reviewed release disagree');
  const observed = await inspect(spec);
  if (observed?.revision !== spec.revision || observed?.clean !== true)
    throw new Error('unverified executor revision');
  return await run(spec);
}
