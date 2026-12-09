import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { realpathSync } from 'node:fs';
import { resolve as resolvePath } from 'node:path';
import { pathToFileURL } from 'node:url';
import { rehearse } from './shared-launch.mjs';

for (const name of ['ANTHROPIC_API_KEY','EXPERIMENT_LOG_DSN']) {
  if (process.env[name]) throw new Error('credential-free executable only');
}
if (process.argv.length !== 3) throw new Error('supply the reviewed local checkout');
const root = realpathSync(process.argv[2]);
const git = (...args) => execFileSync('git',['-C',root,...args],{encoding:'utf8'}).trim();

await rehearse('{"scenario":"scarcity-arena-v1"}', {
  inspect: async () => ({revision:git('rev-parse','HEAD'),
    clean:git('status','--porcelain','--untracked-files=all') === ''}),
  run: async spec => {
    const url = file => pathToFileURL(resolvePath(root,'experiments/scarcity-arena',file));
    const {pilot} = await import(url('runner.mjs'));
    const {plan,MODEL,CAP} = await import(url('pilot.mjs'));
    assert.equal(CAP,spec.ceiling);
    const cases=plan();
    assert.equal(cases.length,spec.requestCount);
    const byPrompt=new Map(cases.map(c=>[c.prompt,c]));
    const starts=new Set();
    let claimed=false, sends=0;
    const reserveSeen = [];
    const journal = async (command,data) => {
      if(command==='reserve'){
        assert.equal(data.cap,spec.ceiling);
        reserveSeen.push(data.cap);
        if(claimed) return false;
        claimed=true;
      }
      if(command==='dispatch'){
        assert(claimed);
        const key=data.kind+':'+data.case_id;
        assert(!starts.has(key));
        starts.add(key);
      }
      return true;
    };
    const transport = async (kind,payload) => {
      const c=byPrompt.get(payload.messages[0].content);
      assert(c);
      assert(starts.has(kind+':'+c.id),'transport preceded its journal marker');
      sends++;
      if(kind==='count') return {input_tokens:320};
      return {model:MODEL,usage:{input_tokens:321,output_tokens:8},stop_reason:'end_turn',
        content:[{type:'text',text:JSON.stringify({answer:c.expected[0]})}]};
    };
    const result=await pilot({journal,transport});
    assert.equal(result.preflight,48);
    assert.equal(result.calls,48);
    assert.equal(starts.size,96);
    await assert.rejects(pilot({journal,transport}),/one-use reservation refused/);
    assert.equal(sends,96);
    assert.equal(reserveSeen.length,2);
    console.log('PASS: pinned arena, 48 count mocks, 48 model mocks, 96 prior markers, zero replay sends, zero external calls');
  }
});
