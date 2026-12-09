import { spawnSync } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import { aggregate,plan,MODEL,MAX_INPUT,MAX_OUTPUT,CAP } from './pilot.mjs';

export async function pilot({transport,journal}) {
  const cases=plan(), payloads=new Map(), answers={};
  let used=0, calls=0, preflight=0;
  let status='failure';
  if (!await journal('reserve', {cap:CAP})) throw new Error('one-use reservation refused');
  const send = async (c, kind, payload) => {
    // A committed marker is required before transport, even on a retry.
    if (await journal('dispatch', {case_id:c.id, kind}) !== true)
      throw new Error('dispatch journal refused');
    return await transport(kind,payload).catch(()=>null);
  };
  try {
    for (const c of cases) {
      const payload={model:MODEL,messages:[{role:'user',content:c.prompt}],
        output_config:{format:{type:'json_schema', schema:c.schema}}};
      const count=await send(c,'count',payload);
      if (!Number.isSafeInteger(count?.input_tokens) || count.input_tokens<=0 ||
          count.input_tokens>MAX_INPUT-256) {
        await journal('event',{c,stage:'count',reason:count?'budget':'transport'});
        throw new Error('preflight refused');
      }
      await journal('event',{c,stage:'count',answer:String(count.input_tokens)});
      payloads.set(c.id,payload); preflight++;
    }
    for (const c of cases) {
      const stage=c.kind==='recognize'?'enumerate':c.kind==='purchase'?'choice':'compare';
      const r=await send(c,'message',{...payloads.get(c.id),max_tokens:MAX_OUTPUT,temperature:0});
      calls++;
      const n=r?.usage?.input_tokens,o=r?.usage?.output_tokens;
      if (r?.model!==MODEL || !Number.isSafeInteger(n) || !Number.isSafeInteger(o) ||
          n<=0||n>MAX_INPUT||o<0||o>MAX_OUTPUT) {
        await journal('event',{c,stage,reason:r?'model':'transport'});
        throw new Error('invalid model envelope');
      }
      used += n+5*o;
      if (used>CAP) throw new Error('budget exceeded');
      let answer=null,reason='schema';
      if (r.stop_reason==='max_tokens') reason='length';
      if (r.stop_reason==='end_turn' && Array.isArray(r.content)) {
        const s=r.content.filter(b=>b.type==='text').map(b=>b.text).join('');
        const match=s.match(/^\s*\{\s*"answer"\s*:\s*"([A-Za-z]+)"\s*\}\s*$/);
        if (match && c.schema.properties.answer.enum.includes(match[1])) answer=match[1];
      }
      if (answer!==null && c.legal && !c.legal.includes(answer)) {
        answers[c.id]=answer;
        await journal('event',{c,stage,answer:'unavailable:'+answer});
      } else if (answer!==null) {
        answers[c.id]=answer;
        await journal('event',{c,stage,answer});
      } else {
        await journal('event',{c,stage,reason,invalid:true});
      }
    }
    status='success';
    return {calls,preflight,api_usd:used/1e6,groups:aggregate(cases,answers)};
  } finally {
    await journal('summary',{status,calls,preflight,
      ...(status==='success'?{api_usd:used/1e6}:{known_minimum_usd:used/1e6}),
      groups:aggregate(cases,answers)});
  }
}
function liveTransport(kind,payload) {
  const endpoint=kind==='count'?'messages/count_tokens':'messages';
  return fetch('https://api.anthropic.com/v1/'+endpoint,{method:'POST',redirect:'error',
    headers:{'content-type':'application/json','anthropic-version':'2023-06-01','x-api-key':process.env.ANTHROPIC_API_KEY},
    signal:AbortSignal.timeout(20000),body:JSON.stringify(payload)})
    .then(r=>{if(!r.ok) throw new Error('API rejected'); return r.json();});
}
function liveJournal(command,data) {
  const env={...process.env}; delete env.ANTHROPIC_API_KEY;
  const r=spawnSync('python3',['-I','-B','experiments/scarcity-arena/journal.py'],{
    env,encoding:'utf8',input:JSON.stringify({command,data})+'\n',timeout:45000,windowsHide:true
  });
  if(r.status!==0 || r.stdout.trim()!=='accepted') throw new Error('journal refused');
  return r.stdout.trim()==='accepted';
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  if(process.env.GITHUB_ACTIONS!=='true'||process.env.GITHUB_REPOSITORY!=='Architekt-future/veritas-protocol'||
      process.env.GITHUB_REF!=='refs/tags/luna-haiku-scarcity-v1'||process.env.GITHUB_REF_PROTECTED!=='true'||
      process.env.GITHUB_RUN_ATTEMPT!=='1'||!process.env.ANTHROPIC_API_KEY) process.exit(1);
  try { await pilot({transport:liveTransport,journal:liveJournal}); console.log('Pilot completed; inspect normalized journal.'); }
  catch {console.error('Pilot stopped; check normalized journal. No automatic retry.'); process.exitCode=1;}
}
