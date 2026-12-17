import assert from 'node:assert/strict';
import { rehearsalPgEnv } from './split-pg-env.mjs';
import {generateKeyPairSync,sign,createHash} from 'node:crypto';
import {spawnSync,execFileSync} from 'node:child_process';
import {mkdtempSync,writeFileSync,readFileSync,rmSync,existsSync,renameSync,chmodSync} from 'node:fs';
import {join,dirname,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {tmpdir} from 'node:os';

// Requires the disposable local PostgreSQL cluster prepared as in
// shared-launch-pg.sh. Never accepts a DSN or reads provider secrets.
const [arena,psql,wrongArena] = process.argv.slice(2).map(p=>resolve(p));
assert.equal(process.argv.length,5);
const here=dirname(fileURLToPath(import.meta.url));
const root=resolve(here,'../..');
const audit=process.env.VERITAS_UID_AUDIT_DIR;
const temp=mkdtempSync(audit?join(audit,'private','fixture-'):join(tmpdir(),'split-launch-'));
const env = rehearsalPgEnv();
function sql(input) {
  return execFileSync(psql,['-XAt','-w','-v','ON_ERROR_STOP=1','-f','-'],
    {env,input,encoding:'utf8',timeout:15000}).trim();
}
assert.equal(sql('SELECT marker FROM public.veritas_shared_lab_guard;'),'disposable-only');
const file=join(temp,'local-review.json');
const receipts=join(temp,'receipts.txt');
const {publicKey,privateKey}=generateKeyPairSync('ed25519');
const controller=execFileSync('git',['-C',root,'rev-parse','HEAD'],{encoding:'utf8'}).trim();
const pin='cade2f138691146760e5fc758db4c98c7e5a60b2';
const expiry=Math.floor(Date.now()/1000)+600;
const fixture={repository:'Architekt-future/veritas-protocol',ref:'refs/tags/rehearsal-only',
  environment:'test-only',expiry,revokedControllers:[],
  reviewerPublicKey:publicKey.export({type:'spki',format:'pem'})};
const document=JSON.stringify({schema:1,repository:fixture.repository,ref:fixture.ref,
  environment:fixture.environment,controller,arena:pin,scenario:'scarcity-arena-v1',
  ceiling:64512,expiresAt:expiry});
const signature=sign(null,Buffer.from(document),privateKey).toString('base64url');
function config(revokedControllers=[],badSig=false) {
  writeFileSync(file,JSON.stringify({...fixture,revokedControllers,
    review:{document,signature:badSig?'A'.repeat(86):signature}}),{mode:0o600});
}
const valid='{"scenario":"scarcity-arena-v1"}';
let nextSubmission=1;
function submitted() {
  if(!audit)return valid;
  const raw=readFileSync(join(audit,'inbox','request-'+nextSubmission++),'utf8');
  assert.equal(raw,valid,'submitter did not provide the canonical mock request');
  return raw;
}
function waitFor(path) {
  const end=Date.now()+30000;
  while(!existsSync(path)&&Date.now()<end)Atomics.wait(new Int32Array(new SharedArrayBuffer(4)),0,0,50);
  assert(existsSync(path),'requester fixture report absent');
}
function crossUidCheck() {
  if(!audit)return;
  assert.equal(audit,'/run/veritas-uid-audit');
  assert(Number.isSafeInteger(Number(process.env.VERITAS_REQUESTER_UID)));
  assert(Number(process.env.VERITAS_REQUESTER_UID)>0);
  assert.notEqual(process.getuid(),Number(process.env.VERITAS_REQUESTER_UID));
  const secret=join(temp,'synthetic-marker.txt');
  writeFileSync(secret,'veritas mock marker only',{mode:0o600});
  const paths={secret,admission:file,log:receipts,socket:join(env.PGHOST,'.s.PGSQL.55438')};
  const digests=()=>[secret,file,receipts].map(p=>createHash('sha256').update(readFileSync(p)).digest('hex'));
  const before=digests();
  const readyTemp=join(audit,'control','ready.tmp');
  writeFileSync(readyTemp,JSON.stringify(paths),{mode:0o644});
  // The stand uses umask 077. Publish only this synthetic readiness record to the requester.
  chmodSync(readyTemp,0o644);
  renameSync(readyTemp,join(audit,'control','ready.json'));
  const report=join(audit,'inbox','report.json');
  waitFor(report);
  const result=JSON.parse(readFileSync(report,'utf8'));
  assert.deepEqual(result,{uid:Number(process.env.VERITAS_REQUESTER_UID),checked:7,submissions:8});
  assert.deepEqual(digests(),before,'requester modified a protected fixture');
  assert.equal(readFileSync(secret,'utf8'),'veritas mock marker only');
  console.log('PASS: requester uid '+result.uid+' vs executor uid '+process.getuid()+
    '; read/write denied on synthetic marker, admission and receipt journal, socket denied; 8 stdin submissions ready');
}
function run(raw=valid,where=arena,fault='reply') {
  return spawnSync(process.execPath,[join(here,'split-executor.mjs'),file,where,psql,receipts,fault],
    {input:raw,encoding:'utf8',env:{PATH:env.PATH,LD_LIBRARY_PATH:env.LD_LIBRARY_PATH,
      ...(process.env.VERITAS_REHEARSAL_PGSOCKET
        ? {VERITAS_REHEARSAL_PGSOCKET:env.PGHOST} : {})},
      timeout:120000,maxBuffer:16384});
}
function deny(raw,error,where) {
  const x=run(raw,where);
  assert.notEqual(x.status,0,x.stdout);
  assert.match(x.stderr,error);
}
function ok(fault,state,sends) {
  const x=run(submitted(),arena,fault);
  assert.equal(x.status,0,x.stderr);
  assert.deepEqual(JSON.parse(x.stdout),{state,sends});
}
function empty() {
  assert.equal(readFileSync(receipts,'utf8'),'');
  assert.equal(sql('SELECT count(*) FROM rehearsal.claims;'),'0');
  assert.equal(sql('SELECT count(*) FROM rehearsal.events;'),'0');
  assert.equal(sql('SELECT remaining FROM rehearsal.budget;'),'64512');
}
function reset() {
  sql('DROP SCHEMA IF EXISTS rehearsal CASCADE;\n' + readFileSync(join(here,'shared-launch-pg.sql'),'utf8'));
  writeFileSync(receipts,'');
}
function arrivals(kind) {
  return readFileSync(receipts,'utf8').trim().split('\n').filter(x=>x.startsWith(kind+':'));
}
try {
  reset();
  config();
  crossUidCheck();
  deny('{"scenario":"not-in-catalogue"}',/unknown scenario/);
  deny('{"scenario":"session-continuity-v1"}',/outside approved rehearsal scope/);
  deny('{"scenario":"scarcity-arena-v1","clock":0}',/noncanonical request/);
  deny('{"scenario":"scarcity-arena-v1","scenario":"scarcity-arena-v1"}',/noncanonical request/);
  deny(valid,/unverified executor revision/,wrongArena);
  config([],true);
  deny(valid,/independent review not verified/);
  config([controller]);
  deny(valid,/review does not authorize this release/);
  config();
  empty();
  console.log('PASS: seven unadmitted requests/configurations produced zero reservations, markers and receipts');
  sql("ALTER TABLE rehearsal.events ADD CONSTRAINT fixture_no_claim CHECK(kind!='claim');");
  deny(valid,/local database rejected operation/);
  empty();
  sql('ALTER TABLE rehearsal.events DROP CONSTRAINT fixture_no_claim;');
  sql("ALTER TABLE rehearsal.events ADD CONSTRAINT fixture_no_count CHECK(kind!='count');");
  deny(valid,/local database rejected operation/);
  assert.equal(readFileSync(receipts,'utf8'),'');
  assert.equal(sql('SELECT remaining FROM rehearsal.budget;'),'0');
  ok('reply','not_dispatched',0);
  console.log('PASS: failed claim rolled budget back; failed dispatch marker made zero receipts and held the claim');
  reset();
  ok('reply','complete_mock',96);
  assert.equal(sql("SELECT count(*) FROM rehearsal.events WHERE kind IN ('count','message');"),'96');
  assert.equal(arrivals('count').length,48);
  assert.equal(arrivals('message').length,48);
  assert.equal(new Set([...arrivals('count'),...arrivals('message')]).size,96);
  ok('reply','not_dispatched',0);
  assert.equal(arrivals('message').length,48);
  console.log('PASS: 48 count + 48 result mocks with 96 prior markers; repeat sent zero');
  reset();
  ok('withhold','completion_and_cost_unconfirmed',49);
  assert.equal(arrivals('message').length,1);
  assert.equal(sql("SELECT count(*) FROM rehearsal.events WHERE kind='message';"),'1');
  for(let i=0;i<4;i++) ok('reply','not_dispatched',0);
  assert.equal(arrivals('message').length,1);
  assert.equal(arrivals('count').length,48);
  assert.equal(sql("SELECT count(*) FROM rehearsal.events WHERE case_id='receiver-reply-unconfirmed' AND kind='result';"),'1');
  assert.equal(sql('SELECT remaining FROM rehearsal.budget;'),'0');
  assert.equal(sql("SELECT rehearsal.reserve('contention-control','" + pin + "',64512);"),'exceeds_cap');
  if(audit)assert.equal(nextSubmission,9);
  console.log('PASS: one receiver arrival without reply; four replays sent zero and reserve remained held');
} finally {rmSync(temp,{recursive:true,force:true});}
