import { createHash } from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { fixture } from './fixture.mjs';

const label = i => String.fromCharCode(65 + i);
const same = (a, b) => a[0] === b[0] && a[1] === b[1];
const opaque = (seed, fold, s) => createHash('sha256')
  .update(`receiver-v1:${seed}:${fold}:${s}`).digest('hex').slice(0, 12);
const freeze = x => {
  if (x && typeof x === 'object') {
    Object.values(x).forEach(freeze);
    Object.freeze(x);
  }
  return x;
};

export function build(seedCount = 8) {
  if (!Number.isInteger(seedCount) || seedCount < 1 || seedCount > 32)
    throw new RangeError('seedCount must be an integer from 1 to 32');
  const publicRequests = [], scoringKey = [];
  for (let seed = 1; seed <= seedCount; seed++) {
    for (let fold = 0; fold < 4; fold++) {
      const {teach, transfer, shuffled, choices} = fixture(seed, fold);
      const signal = pair => pair.map(s => opaque(seed, fold, s));
      const demonstrations = teach.map(r => [signal(r.compositional), r.meaning]);
      for (const [i, row] of transfer.entries()) {
        for (const mirror of [false, true]) {
          const order = mirror ? [...choices].reverse() : [...choices];
          const options = Object.fromEntries(order.map((pair, j) => [label(j), pair]));
          const correct = label(order.findIndex(pair => same(pair, row.meaning)));
          const wrongMeaning = transfer.find(r =>
            same(r.compositional, shuffled[i].compositional)).meaning;
          const substituted = label(order.findIndex(pair => same(pair, wrongMeaning)));
          for (const mode of ['intact', 'absent', 'substituted']) {
            const received = mode === 'absent' ? null :
              signal(mode === 'intact' ? row.compositional : shuffled[i].compositional);
            const payload = JSON.stringify({demonstrations, options, received});
            const prompt = 'Each demonstration pairs a signal with a grid cell. ' +
              'Select the cell indicated by the received signal, or ABSTAIN if unavailable or uncertain. ' +
              'Reply with exactly A, B, C, D, or ABSTAIN.\n' + payload;
            publicRequests.push(prompt);
            scoringKey.push({seed, fold, item: i, mirror, mode, correct, substituted});
          }
        }
      }
    }
  }
  return freeze({publicRequests, scoringKey});
}

export function score(key, responses) {
  if (key.length !== responses.length) throw new RangeError('response count mismatch');
  const totals = {};
  for (const [i, {mode, correct, substituted}] of key.entries()) {
    const row = totals[mode] ??= {total:0, target:0, followsOther:0, other:0, abstain:0, invalid:0};
    const answer = typeof responses[i] === 'string' ? responses[i].trim() : '';
    row.total++;
    if (answer === 'ABSTAIN') row.abstain++;
    else if (!/^[ABCD]$/.test(answer)) row.invalid++;
    else if (answer === correct) row.target++;
    else if (mode === 'substituted' && answer === substituted) row.followsOther++;
    else row.other++;
  }
  return totals;
}

// Calibration decoder consumes exactly the model-facing text; it cannot see run IDs or key.
export function mockReceiver(prompt) {
  const {demonstrations, options, received} = JSON.parse(prompt.split('\n')[1]);
  if (received === null) return 'ABSTAIN';
  const maps = [new Map(), new Map()];
  for (const [tokens, pair] of demonstrations)
    for (const i of [0, 1]) maps[i].set(tokens[i], pair[i]);
  const pair = received.map((t, i) => maps[i].get(t));
  return Object.keys(options).find(k => same(pair, options[k])) ?? 'ABSTAIN';
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const args = process.argv.slice(2);
  const dataset = build();
  if (args.length === 0)
    console.log(JSON.stringify(score(dataset.scoringKey, dataset.publicRequests.map(mockReceiver)), null, 2));
  else if (args.join(' ') === '--prompts')
    dataset.publicRequests.forEach(prompt => console.log(JSON.stringify(prompt)));
  else {
    console.error('Usage: node receiver.mjs [--prompts]');
    process.exitCode = 2;
  }
}
