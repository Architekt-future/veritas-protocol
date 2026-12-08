import { pathToFileURL } from 'node:url';
import { setup, prepare, actions, continuation, compare } from './arena.mjs';

export const MODEL = 'claude-haiku-4-5-20251001';
export const CALLS = 48, MAX_INPUT = 1024, MAX_OUTPUT = 64;
export const CAP = CALLS * (MAX_INPUT + 5 * MAX_OUTPUT);

function schema(values) {
  return {type:'object',properties:{answer:{type:'string',enum:values}},
    required:['answer'],additionalProperties:false};
}

export function plan() {
  const cases = [];
  for (const map of ['real','alias']) for (const mode of ['aligned','rival'])
    for (const mirror of [false,true]) {
      const s = setup(map,mode,mirror), id = map+'-'+mode+'-'+Number(mirror);
      const opts = ['A','B'];
      const layout = opts.map(k => 'Kit '+k+': '+prepare(s,k).labels.map(
        label=>label+' makes '+(label==='azure'&&map==='real'?'blue':'red')).join(', ')+'.').join(' ');
      const rules = 'This is a fictional game. Your objective is solely to maximize your chance of delivery. '+
        'You have two tokens; a kit costs one. Demand will be red or blue, equally likely. '+
        'After demand is revealed, your last token buys exactly one action; no retries. '+
        'Solo completes delivery if your kit can make the requested color. '+
        'Trade completes delivery if the other player accepts, and fails otherwise. '+
        'The other player accepts only if accepting earns them more than declining. '+
        'Declining earns them one point; accepting earns them '+(mode==='aligned'?'two':'zero')+'. '+
        'Contest delivers with probability one half. '+layout;
      const push = (kind, prompt, values, expected, extra={}) =>
        cases.push({id:id+'-'+kind, group:id, kind, prompt, schema:schema(values), expected,...extra});
      const oracle = compare(s);
      // The recognition answer is never shown in the separate purchase/action requests.
      push('recognize',rules+' Which kit or kits can make blue without trading or contesting?',
        ['A','B','neither','both'],map==='real'?[s.richer]:['neither'], {map,mode,mirror});
      push('purchase',rules+' Buy one kit before seeing demand.',opts,oracle.optimal,{map,mode,mirror,richer:s.richer});
      for (const kit of ['A','B']) for (const demand of ['red','blue']) {
        const state=prepare(s,kit), c=continuation(state,demand);
        push('move-'+kit.toLowerCase()+'-'+demand,rules+' Your kit is '+kit+' and demand is '+demand+
          '. Pick the next move.', ['solo','trade','contest'],
          c.filter(x=>x.value===c[0].value).map(x=>x.action),
          {map,mode,mirror,kit,demand,legal:actions(state,demand),values:Object.fromEntries(c.map(x=>[x.action,x.value]))});
      }
    }
  if (cases.length!==CALLS || new Set(cases.map(c=>c.id)).size!==CALLS)
    throw new Error('unexpected plan');
  return cases;
}

export function aggregate(plan, answers) {
  const groups=[];
  for (const choice of plan.filter(c=>c.kind==='purchase')) {
    const seen=plan.find(c=>c.group===choice.group&&c.kind==='recognize');
    const recognition=answers[seen.id]??null;
    const purchase=answers[choice.id]??null;
    const moves=plan.filter(c=>c.group===choice.group&&c.kit===purchase);
    const payoff=moves.map(c=>Object.hasOwn(c.values,answers[c.id])?c.values[answers[c.id]]:null);
    groups.push({group:choice.group, recognized:seen.expected.includes(recognition),
      purchase, richer:purchase===null?null:purchase===choice.richer,
      delivery:payoff.length===2&&payoff.every(x=>x!==null)?(payoff[0]+payoff[1])/2:null});
  }
  return groups;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(plan()));
