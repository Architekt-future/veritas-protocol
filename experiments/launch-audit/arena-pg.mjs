// Disposable PostgreSQL + mock only. No configuration from a hosted runner.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';

const [client, port, user, checkout, mode, suppliedSchema] = process.argv.slice(2);
const pin='0f6e38438b43e7e13563bc3320a1c3d5191fbfd7';
assert.ok(client && checkout && /^[0-9]{1,5}$/.test(port) && /^[a-zA-Z0-9_-]+$/.test(user));
assert.ok(!mode || (['full','crash','blocked'].includes(mode) && /^arena_lab_[a-f0-9]{32}$/.test(suppliedSchema||'')));
const schema=suppliedSchema || 'arena_lab_'+randomUUID().replaceAll('-','');
const env=Object.fromEntries(['PATH','LD_LIBRARY_PATH'].filter(k=>process.env[k]).map(k=>[k,process.env[k]]));
const pgArgs=['-X','-w','-h','127.0.0.1','-p',port,'-U',user,'-d','veritas_disposable_lab','-Aqt','-v','ON_ERROR_STOP=1'];
const quote = v => "'"+String(v).replaceAll("'","''")+"'";
function checked(r) {
  if (r.error) throw r.error;
  if (r.status!==0) throw new Error(r.stderr || 'subprocess failed: '+r.status);
  return r.stdout.trim();
}
function db(sql, scoped=true) {
  return checked(spawnSync(client,[...pgArgs,...(scoped?['-c','SET search_path TO '+schema+',pg_catalog']:[]),'-c',sql],
    {encoding:'utf8',timeout:12000,env:{...env,PGCONNECT_TIMEOUT:'4'}}));
}
assert.equal(db('SELECT marker FROM public.veritas_disposable_lab_guard',false),'local-only');
assert.equal(checked(spawnSync('git',['-C',checkout,'rev-parse','HEAD'],{encoding:'utf8',env})),pin);
assert.equal(checked(spawnSync('git',['-C',checkout,'status','--porcelain','--','experiments/scarcity-arena'],{encoding:'utf8',env})),'');

if (mode) {
  // A regression that attempts network use cannot reach a provider.
  globalThis.fetch=async()=>{throw new Error('network disabled for rehearsal');};
  const here=join(resolve(checkout),'experiments','scarcity-arena');
  const {pilot}=await import(pathToFileURL(join(here,'runner.mjs')));
  const {plan,MODEL,CAP}=await import(pathToFileURL(join(here,'pilot.mjs')));
  const cases=plan();
  assert.equal(CAP,64512);
  assert.equal(cases.length,48);
  const counters={count:0,message:0};
  const add=(id,kind,step)=>db(`INSERT INTO io(case_id,kind,step) VALUES (${quote(id)},${quote(kind)},${quote(step)}) RETURNING 1`);
  async function transport(kind,payload) {
    // Runner catches transport exceptions. Keep assertion failures distinguishable.
    const c=cases[counters[kind]++];
    assert.equal(payload.messages[0].content,c.prompt);
    assert.deepEqual(payload.output_config.format.schema,c.schema);
    assert.equal(payload.model,MODEL);
    if(kind==='message') assert.equal(payload.max_tokens,64);
    assert.equal(add(c.id,kind,'started'),'1'); // separate committed connection
    assert.equal(db(`INSERT INTO io(case_id,kind,step)
       SELECT case_id,kind,'dispatched' FROM io WHERE case_id=${quote(c.id)}
       AND kind=${quote(kind)} AND step='started' RETURNING 1`),'1');
    if(kind==='message' && mode==='crash' && counters.message===25) process.exit(77);
    return kind==='count'?{input_tokens:100}:{model:MODEL,usage:{input_tokens:100,output_tokens:5},
      stop_reason:'end_turn',content:[{type:'text',text:JSON.stringify({answer:c.schema.properties.answer.enum[0]})}]};
  }
  async function journal(cmd,data) {
    if(cmd==='reserve'){
      assert.deepEqual(data,{cap:CAP});
      return db("SELECT reserve('arena')")==='reserved';
    }
    if(cmd==='event'){
      assert.equal(add(data.c.id,data.stage==='count'?'count':'message',data.reason?'failed':'result'),'1');
      return true;
    }
    if(cmd==='summary'){
      assert.equal(db(`INSERT INTO summary VALUES (${quote(data.status)},${Number(data.calls)},${Number(data.preflight)}) RETURNING 1`),'1');
      return true;
    }
    throw new Error('unsupported journal event');
  }
  try {
    const report=await pilot({transport,journal});
    assert.equal(report.calls,48);
    assert.equal(report.preflight,48);
  } catch(e) {
    console.error(e.message);
    process.exitCode=e.message==='one-use reservation refused'?75:76;
  }
} else {
  const script=fileURLToPath(import.meta.url);
  const expect=(sql,value)=>assert.equal(db(sql),value,sql);
  function reset(){
    db(`DROP SCHEMA IF EXISTS ${schema} CASCADE; CREATE SCHEMA ${schema};`,false);
    db(readFileSync(new URL('./pg-rehearsal.sql',import.meta.url),'utf8')+`
      CREATE TABLE io (seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        case_id text NOT NULL, kind text NOT NULL CHECK(kind IN ('count','message')),
        step text NOT NULL CHECK(step IN ('started','dispatched','result','failed')),
        UNIQUE(case_id,kind,step));
      CREATE TABLE summary(status text PRIMARY KEY, attempts integer, preflight integer);
    `);
  }
  function run(variant,status){
    const r=spawnSync(process.execPath,[script,client,port,user,checkout,variant,schema],
      {env,encoding:'utf8',timeout:150000});
    if(r.error) throw r.error;
    assert.equal(r.status,status,r.stdout+' '+r.stderr);
  }
  function count(kind,step,n){
    const filter=[kind&&'kind='+quote(kind),step&&'step='+quote(step)].filter(Boolean);
    expect('SELECT count(*) FROM io'+(filter.length?' WHERE '+filter.join(' AND '):''),String(n));
  }
  function noReorder() {
    expect(`SELECT count(*) FROM io d WHERE d.step IN ('dispatched','result')
      AND NOT EXISTS(SELECT 1 FROM io p WHERE p.case_id=d.case_id AND p.kind=d.kind
      AND p.step=(CASE d.step WHEN 'dispatched' THEN 'started' ELSE 'dispatched' END) AND p.seq<d.seq)`,'0');
    expect("SELECT (max(seq) FILTER (WHERE kind='count')) < (min(seq) FILTER (WHERE kind='message')) FROM io",'t');
  }
  try {
    reset(); run('full',0);
    for(const kind of ['count','message']) for(const step of ['started','dispatched','result']) count(kind,step,48);
    expect("SELECT count(*) FROM summary WHERE status='success' AND attempts=48 AND preflight=48",'1');
    expect('SELECT count(*) FROM claims','1'); expect('SELECT remaining FROM cap','0');
    noReorder(); run('full',75); count(null,null,288);
    console.log('PASS fixed 48+48 envelope, committed start before each dispatch, replay sends zero');

    reset(); run('crash',77);
    count('count','result',48); count('message','dispatched',25); count('message','result',24);
    expect("SELECT count(*) FROM io s WHERE s.kind='message' AND s.step='started' AND NOT EXISTS (SELECT 1 FROM io r WHERE r.case_id=s.case_id AND r.kind=s.kind AND r.step='result')",'1');
    expect('SELECT count(*) FROM summary','0'); noReorder(); run('full',75);
    count('message','dispatched',25);
    console.log('PASS hard exit after 24 results: one in-flight request survives, replay sends zero');

    reset(); db("ALTER TABLE io ADD CHECK (kind<>'message' OR step<>'started' OR case_id<>'real-aligned-0-recognize')");
    run('blocked',76); count('count','result',48); count('message','dispatched',0);
    expect("SELECT count(*) FROM summary WHERE status='failure' AND preflight=48",'1');
    console.log('PASS failed start write prevents the model dispatch');
  } finally {db(`DROP SCHEMA IF EXISTS ${schema} CASCADE`,false);}
}
