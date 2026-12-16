import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { realpathSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { rehearse } from './shared-launch.mjs';
const root=realpathSync(process.argv[2]);
const psql=realpathSync(process.argv[3]);
assert.equal(process.argv.length,4);
for(const k of ['ANTHROPIC_API_KEY','EXPERIMENT_LOG_DSN'])
  if(process.env[k]) throw new Error('credentials are not allowed');
const PIN='cade2f138691146760e5fc758db4c98c7e5a60b2';
const SLOT='scarcity-arena-v1';
const mode=process.env.ARENA_REHEARSAL_FAULT??'none';
assert(['none','exit'].includes(mode));
const env={PATH:process.env.PATH,LD_LIBRARY_PATH:process.env.LD_LIBRARY_PATH,
  PGHOST:'127.0.0.1',PGPORT:'55438',PGUSER:'agent',PGPASSWORD:'',
  PGDATABASE:'veritas_shared_launch_lab',PGSSLMODE:'disable'};
function query(sql) {
  const x=spawnSync(psql,['-XAt','--no-password','-v','ON_ERROR_STOP=1','-f','-'],
    {env,input:sql,encoding:'utf8',timeout:15000});
  if(x.status!==0) throw new Error('local database rejected operation');
  return x.stdout.trim();
}
assert.equal(query('SELECT marker FROM public.veritas_shared_lab_guard;'),'disposable-only');
const validate=(s)=>{assert.match(s,/^[a-z0-9_-]{0,48}$/);return "'"+s+"'";};
const add=(id,kind,stage='')=>{
  const key=kind==='result'?id+'-'+stage:id;
  let outcome=query("INSERT INTO rehearsal.events(slot,revision,case_id,kind) VALUES ('"+SLOT+"','"+PIN+"',"+validate(key)+","+validate(kind)+") ON CONFLICT DO NOTHING;");
  if(outcome!=='INSERT 0 1') throw new Error('duplicate start or event');
};
const git=(...args)=>{const x=spawnSync('git',['-C',root,...args],{encoding:'utf8'});
  assert.equal(x.status,0);return x.stdout.trim();};
const r=await rehearse('{"scenario":"scarcity-arena-v1"}',{
  inspect:async()=>({revision:git('rev-parse','HEAD'), clean:git('status','--porcelain','--untracked-files=all')===''}),
  run:async spec=>{
    const file=name=>pathToFileURL(resolve(root,'experiments/scarcity-arena',name));
    const {pilot}=await import(file('runner.mjs'));
    const {plan,MODEL,CAP}=await import(file('pilot.mjs'));
    const cases=plan();
    assert.equal(CAP,spec.ceiling);
    assert.equal(cases.length,spec.requestCount);
    const lookup=new Map(cases.map(c=>[c.prompt,c]));
    let counts=0,messages=0;
    const journal=async(command,d)=>{
      if(command==='reserve'){
        assert.equal(d.cap,CAP);
        return query("SELECT rehearsal.reserve('"+SLOT+"','"+PIN+"',"+CAP+");")==='reserved';
      }
      if(command==='dispatch') add(d.case_id,d.kind);
      else if(command==='event') add(d.c.id,'result',d.stage);
      else if(command==='summary') add('','summary');
      else throw new Error('unexpected command');
      return true;
    };
    const transport=async(kind,payload)=>{
      const c=lookup.get(payload.messages[0].content);
      assert(c);
      assert.equal(query("SELECT count(*) FROM rehearsal.events WHERE slot='"+SLOT+"' AND case_id="+validate(c.id)+" AND kind="+validate(kind)+";"),'1');
      if(kind==='count'){counts++;return {input_tokens:320};}
      messages++;
      if(mode==='exit'&&messages===25)process.exit(86);
      return {model:MODEL,usage:{input_tokens:321,output_tokens:8},stop_reason:'end_turn',
        content:[{type:'text',text:JSON.stringify({answer:c.expected[0]})}]};
    };
    try{
      const data=await pilot({transport,journal});
      assert.equal(counts,48);
      assert.equal(messages,48);
      return {state:'complete',calls:data.calls};
    }catch(error){
      if(/one-use reservation refused/.test(error.message)){
        assert.equal(counts+messages,0);
        return {state:'duplicate',calls:0};
      }
      throw error;
    }
  }
});
console.log(JSON.stringify(r));
