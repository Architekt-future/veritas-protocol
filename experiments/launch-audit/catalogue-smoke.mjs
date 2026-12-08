import { appendFileSync, writeFileSync } from 'node:fs';
import {offlineLane} from './catalogue.mjs';

const path = process.argv[2];
if (!path) throw new Error('pass a new journal filename');
writeFileSync(path, '', { flag:'wx' });
const lane = offlineLane({
  grants:[['scarcity-arena-v1',64512],['session-continuity-v1',172032]],
  cap:236544,
  journal: e => { appendFileSync(path, JSON.stringify(e) + '\n'); }
});
const results=[];
for (const scenario of ['scarcity-arena-v1','session-continuity-v1','scarcity-arena-v1'])
  results.push(await lane.replay(JSON.stringify({scenario})));
console.log(JSON.stringify({mode:'offline',results}));
