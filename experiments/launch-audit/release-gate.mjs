import { createPublicKey, verify } from 'node:crypto';
import { rehearse } from './shared-launch.mjs';
const sha=/^[a-f0-9]{40}$/;
const entryKeys=['schema','repository','ref','environment','controller','arena','scenario','ceiling','expiresAt'];

export function verifyReview({document, signature}, trust, now) {
  if(typeof document!=='string'||document.length>640||
     typeof signature!=='string'||!/^[A-Za-z0-9_-]{86}$/.test(signature))
    throw new Error('invalid release attestation envelope');
  let v;
  try {v=JSON.parse(document);} catch {throw new Error('invalid review JSON');}
  if(!v||Array.isArray(v)||Object.getPrototypeOf(v)!==Object.prototype||
     document!==JSON.stringify(Object.fromEntries(entryKeys.map(k=>[k,v[k]]))))
    throw new Error('noncanonical review');
  const key=createPublicKey(trust.reviewerPublicKey);
  const bytes=Buffer.from(signature,'base64url');
  if(bytes.length!==64||bytes.toString('base64url')!==signature||
     key.asymmetricKeyType!=='ed25519'||!verify(null,Buffer.from(document),key,bytes))
    throw new Error('independent review not verified');
  if(v.schema!==1||v.repository!==trust.repository||v.ref!==trust.ref||
     v.environment!==trust.environment||typeof v.controller!=='string'||typeof v.arena!=='string'||!sha.test(v.controller)||!sha.test(v.arena)||
     v.scenario!=='scarcity-arena-v1'||v.ceiling!==64512||
     !Number.isSafeInteger(now)||!Number.isSafeInteger(v.expiresAt)||now>=v.expiresAt||
     !(trust.revokedControllers instanceof Set)||trust.revokedControllers.has(v.controller))
    throw new Error('review does not authorize this release');
  return Object.freeze(v);
}

// Exported for credential-free rehearsal only. In deployment these adapters,
// the reviewer key, revocation state and clock must come from a trusted host,
// never a request body, branch, environment proposed by a researcher, or PR.
export async function guardedRehearsal(raw,{review,trust,now,observe,inspect,run}) {
  const grant=verifyReview(review,trust,now);
  const host=await observe();
  if(host?.protected!==true||host.repository!==grant.repository||host.ref!==grant.ref||
     host.environment!==grant.environment||host.controller!==grant.controller)
    throw new Error('protected executor identity not verified');
  return rehearse(raw,{
    inspect: async spec=>{
      if(spec.scenario!==grant.scenario||spec.revision!==grant.arena||spec.ceiling!==grant.ceiling)
        throw new Error('review does not cover admitted scenario');
      return inspect(spec);
    },
    run
  });
}
