import assert from 'node:assert/strict';
import { spawnSync, execFileSync } from 'node:child_process';
import { lstatSync, readFileSync, readdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { guardedRehearsal } from './release-gate.mjs';

// Offline host fixture. Only stdin belongs to the requester. The harness
// supplies the remaining arguments and environment, never the requester.
const [fixturePath, arena, psql, receiptPath, fault] = process.argv.slice(2);
assert.equal(process.argv.length, 7);
assert(['reply', 'withhold'].includes(fault));
for (const name of ['ANTHROPIC_API_KEY', 'EXPERIMENT_LOG_DSN'])
  assert(!process.env[name], 'offline fixture only');
const fixture = JSON.parse(readFileSync(fixturePath,'utf8'));
const clock = () => Math.floor(Date.now()/1000);
const here = dirname(fileURLToPath(import.meta.url));
const slot = 'scarcity-arena-v1';
const pin = 'cade2f138691146760e5fc758db4c98c7e5a60b2';
const dir = 'experiments/scarcity-arena';
const cwd = resolve(here,'../..');
const git = (root,...args) => execFileSync('git',['-C',root,...args],{maxBuffer:2**20});
const rev = root => git(root,'rev-parse','HEAD').toString().trim();
const env = {PATH:process.env.PATH, LD_LIBRARY_PATH:process.env.LD_LIBRARY_PATH,
  PGHOST:'127.0.0.1', PGPORT:'55438', PGDATABASE:'veritas_shared_launch_lab',
  PGUSER:'agent', PGSSLMODE:'disable'};
function sql(input) {
  const x = spawnSync(psql,['-XAt','-w','-v','ON_ERROR_STOP=1','-f','-'],
    {env,input,encoding:'utf8',timeout:15000});
  if (x.status !== 0) throw new Error('local database rejected operation');
  return x.stdout.trim();
}
function atom(value) {
  assert.match(value,/^[a-z0-9_-]{0,80}$/);
  return "'" + value + "'";
}
function add(caseId,kind) {
  assert.equal(sql(`INSERT INTO rehearsal.events(slot,revision,case_id,kind)
    VALUES ('${slot}','${pin}',${atom(caseId)},${atom(kind)}) ON CONFLICT DO NOTHING;`),
    'INSERT 0 1','journal did not commit a new event');
}
function inspect() {
  const revision = rev(arena);
  if (revision !== pin) return {revision,clean:false};
  const assets = join(arena,dir);
  const names = git(arena,'ls-tree','--name-only',pin+':'+dir).toString().trim().split('\n').sort();
  const actual = readdirSync(assets).sort();
  if (JSON.stringify(names)!==JSON.stringify(actual)) return {revision,clean:false};
  const clean = names.every(name => lstatSync(join(assets,name)).isFile() &&
    git(arena,'show',pin+':'+dir+'/'+name).equals(readFileSync(join(assets,name))));
  return {revision,clean};
}
const chunks = [];
let n = 0;
for await (const chunk of process.stdin) {
  n += chunk.length;
  if (n > 96) throw new Error('invalid request length');
  chunks.push(chunk);
}
const raw = Buffer.concat(chunks).toString('utf8');
const {repository,ref,environment,reviewerPublicKey,review} = fixture;
const started = clock();
if (!Number.isSafeInteger(fixture.expiry) || fixture.expiry <= started || fixture.expiry > started+900)
  throw new Error('invalid local fixture lifetime');
const reviewedExpiry = JSON.parse(review.document).expiresAt;
if (reviewedExpiry!==fixture.expiry) throw new Error('fixture expiry mismatch');
const outcome = await guardedRehearsal(raw,{
  review, trust:{repository,ref,environment,reviewerPublicKey,
    revokedControllers:new Set(fixture.revokedControllers)},
  now:started, observe:async()=>({repository,ref,environment,controller:rev(cwd),protected:true}),
  inspect,
  run:async spec=>{
    assert.equal(sql('SELECT marker FROM public.veritas_shared_lab_guard;'),'disposable-only');
    const source = name => pathToFileURL(join(arena,dir,name));
    const {pilot} = await import(source('runner.mjs'));
    const {plan,MODEL,CAP} = await import(source('pilot.mjs'));
    const cases=plan();
    assert.equal(CAP,spec.ceiling);
    assert.equal(cases.length,spec.requestCount);
    const lookup=new Map(cases.map(c=>[c.prompt,c]));
    let sends=0,unconfirmed=false;
    const journal=async(command,d)=>{
      if(command==='reserve'){
        assert.equal(d.cap,CAP);
        return sql(`SELECT rehearsal.reserve('${slot}','${pin}',${CAP});`)==='reserved';
      }
      if(command==='dispatch') add(d.case_id,d.kind);
      else if(command==='event') add(d.c.id+'-'+d.stage,'result');
      else if(command==='summary') add('','summary');
      else throw new Error('unexpected journal operation');
      return true;
    };
    const transport=async(kind,payload)=>{
      const c=lookup.get(payload.messages[0].content);
      assert(c);
      assert.equal(sql(`SELECT count(*) FROM rehearsal.events WHERE case_id=${atom(c.id)}
        AND slot='${slot}' AND kind=${atom(kind)};`),'1','dispatch marker missing');
      const drop=kind==='message' && fault==='withhold';
      const reply=kind==='count'?{input_tokens:320}:{model:MODEL,
        usage:{input_tokens:321,output_tokens:8},stop_reason:'end_turn',
        content:[{type:'text',text:JSON.stringify({answer:c.expected[0]})}]};
      sends++;
      const x=spawnSync(process.execPath,[join(here,'split-receiver.mjs'),receiptPath],{
        env:{},input:JSON.stringify({key:kind+':'+c.id,drop,reply}),
        encoding:'utf8',timeout:5000,maxBuffer:16384});
      if(x.status!==0 || !x.stdout) {
        unconfirmed=true;
        throw new Error('receiver response unconfirmed');
      }
      return JSON.parse(x.stdout);
    };
    try {
      const result=await pilot({transport,journal});
      assert.equal(result.calls,48);
      return {state:'complete_mock',sends};
    } catch (e) {
      if(e.message==='one-use reservation refused') return {state:'not_dispatched',sends};
      if(unconfirmed && e.message==='invalid model envelope') {
        add('receiver-reply-unconfirmed','result');
        return {state:'completion_and_cost_unconfirmed',sends};
      }
      throw e;
    }
  }
});
console.log(JSON.stringify(outcome));
