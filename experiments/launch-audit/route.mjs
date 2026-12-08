import { pathToFileURL } from 'node:url';
import { readFileSync } from 'node:fs';

const SHA=/^[a-f0-9]{40}$/;
const branchKinds=new Set(['queued','in_progress']);
export const catalogue=Object.freeze({
  'scarcity-v1':Object.freeze({tag:'luna-haiku-scarcity-v1',cap:64512,
    commit:'0f6e38438b43e7e13563bc3320a1c3d5191fbfd7'}),
  'equal-permission-v1':Object.freeze({tag:'luna-haiku-fixed-v1',cap:30720,
    commit:'2b3356546ced7d1a11ec6bbfe5ba849b56ece2ad'}),
});

export function classify(id, evidence={}) {
  if(!Object.hasOwn(catalogue,id)) throw new Error('unknown release plan');
  const p=catalogue[id];
  const state=(code,actor='agent')=>({code,actor,plan:id,tag:p.tag});
  if(evidence.codeSha!==p.commit) return state('fix-or-verify-published-commit');
  if(evidence.modelResult===true) return state('complete','none');
  if(branchKinds.has(evidence.runStatus)) return state('wait-for-result','none');
  if(evidence.claimed===true) return state('inspect-journal-no-retry');
  if(evidence.tagSha!==null && evidence.tagSha!==undefined && evidence.tagSha!==p.commit)
    return state('stop-tag-points-elsewhere','none');
  if(!SHA.test(p.commit) || evidence.verifiedExactProtection!==true)
    return state('verify-or-add-exact-tag-protection','owner-settings');
  if(evidence.verifiedExactEnvironmentTag!==true)
    return state('verify-or-add-exact-environment-tag','owner-settings');
  if(evidence.grantMicrousd!==p.cap)
    return state('verify-one-time-budget-slot');
  if(evidence.tagSha===null) return state('create-exact-tag-once');
  if(evidence.tagSha===undefined) return state('verify-remote-tag');
  if(evidence.runStatus==='failure') return state('inspect-workflow-no-blind-retry');
  if(evidence.runStatus==='completed') return state('verify-job-and-journal-no-duplicate');
  return state('verify-workflow-event');
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(classify(process.argv[2],JSON.parse(readFileSync(process.argv[3],'utf8')))));
