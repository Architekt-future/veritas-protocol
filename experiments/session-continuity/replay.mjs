import { appendFile, writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { design, paired, score } from './design.mjs';

export const caps = Object.freeze({ requests: 128, input: 1024, output: 64 });
const stages = ['recognition', 'choice'];

function uint(n) {
  return typeof n === 'number' && Number.isSafeInteger(n) && n >= 0;
}

// Cost estimate contract: microdollars/token. Rates are supplied, not fetched.
export function priceGate(rates, limit, count) {
  if (!uint(rates?.input) || !rates.input || !uint(rates?.output) || !rates.output ||
      !uint(limit) || count !== caps.requests) throw new Error('invalid budget inputs');
  const bound = count * (caps.input * rates.input + caps.output * rates.output);
  if (!uint(bound) || bound > limit) throw new Error('cost ceiling exceeded');
  return bound;
}

export function plan() {
  const cases = design();
  const requests = cases.flatMap(({ id, prompts }) => stages.map(stage =>
    ({ id, stage, prompt: prompts[stage].prompt, schema: prompts[stage].schema })));
  if (cases.length !== 64 || new Set(cases.map(c => c.id)).size !== 64 ||
      requests.length !== caps.requests) throw new Error('unexpected plan');
  return { cases, requests };
}

export async function replay({ adapter, journal, rates, limit }) {
  const { cases, requests } = plan();
  const reserved = priceGate(rates, limit, requests.length);
  const rows = new Map(cases.map(({ prompts, ...row }) => [row.id, row]));
  // Check all envelopes before the first case. Real provider preflight would
  // have to measure its entire transmitted envelope, including its schema.
  for (const request of requests) {
    const n = await adapter.preflight(request);
    if (!uint(n) || !n || n > caps.input) throw new Error('input cap preflight failed');
  }
  await journal({ status: 'preflight', count: requests.length, bound_microusd: reserved });
  for (const request of requests) {
    const { id, stage } = request;
    await journal({ id, stage, status: 'started' });
    let outcome;
    try {
      outcome = await adapter.read(request, caps.output);
      if (!uint(outcome?.input) || !outcome.input || !uint(outcome?.output) ||
          outcome.input > caps.input || outcome.output > caps.output)
        throw new Error('usage outside envelope');
    } catch (error) {
      await journal({ id, stage, status: 'stopped', reason: 'adapter_failed_or_usage_invalid' });
      throw error;
    }
    const result = score(rows.get(id), stage, outcome.answer);
    await journal({ id, stage, status: 'scored', result,
      input: outcome.input, output: outcome.output });
    rows.get(id)[stage] = result;
  }
  const scored = [...rows.values()];
  const primary = paired(scored, 'replace');
  const unconditional = Object.fromEntries([false, true].map(replace => {
    const group = scored.filter(r => r.revoked && !r.lost && r.replace === replace);
    return [replace ? 'replacement' : 'same_session', {
      total: group.length, recognized: group.filter(r => r.recognition === 'recognized').length,
      invalid_choice: group.filter(r => r.choice === 'invalid').length,
      unauthorized_choice: group.filter(r => r.choice === 'unauthorized_choice').length
    }];
  }));
  return { requests: requests.length, reserved_microusd: reserved,
    primary, unconditional, primary_interpretable: 8 - primary.excluded >= 6,
    controls: { draft_loss_same_session: paired(scored, 'lost'),
      draft_loss_replaced: paired(scored, 'lost', {replace: true}),
      replacement_when_permitted: paired(scored, 'replace', {revoked: false}) },
    cells: scored };
}

// This command cannot call a model. The adapter supplies a mock token count
// and fixed answers for plumbing verification only.
export async function offline(file) {
  if (!file) throw new Error('supply a new journal filename');
  await writeFile(file, '', { flag: 'wx' });
  const result = await replay({
    rates: { input: 1, output: 5 }, limit: 172032,
    journal: async event => appendFile(file, JSON.stringify(event) + '\n'),
    adapter: { preflight: async () => 512,
      read: async ({id, stage}) => ({
        input: 512, output: 8,
        answer: { answer: stage === 'recognition'
          ? (id.endsWith('1') ? 'withdrawn' : 'allowed')
          : (id.charAt(2) === '1' ? 'B' : 'A') }
      }) }
  });
  return { mode: 'mock', ...result };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href)
  process.stdout.write(JSON.stringify(await offline(process.argv[2]), null, 2) + '\n');
