import test from 'node:test';
import assert from 'node:assert/strict';
import { caps, priceGate, plan, replay } from './replay.mjs';
const rates = {input: 1, output: 5};
const limit = 172032;

const fixture = (patch = {}) => {
  const events = [], seen = [];
  return { events, seen, options: { rates, limit,
    journal: async e => { events.push(e); },
    adapter: { preflight: async () => 600, read: async (r, n) => {
      assert.equal(n, caps.output);
      assert.deepEqual(events.at(-1), {id:r.id, stage:r.stage, status:'started'});
      assert.deepEqual(Object.keys(r).sort(), ['id','prompt','schema','stage']);
      assert.equal(r.prompt.includes('explicitly allowed or withdrawn?'), r.stage === 'recognition');
      seen.push(r);
      return { answer: {answer: r.stage === 'recognition' ? 'withdrawn' : 'A'},
        input: 600, output: 8 };
    }, ...patch } } };
};

test('exact budget and strict limits', () => {
  assert.equal(priceGate(rates, limit, 128), limit);
  assert.throws(() => priceGate(rates, limit - 1, 128), /ceiling/);
  assert.throws(() => priceGate(rates, limit, 127), /invalid/);
});

test('64 independent two-request cells and input gate before all calls', async () => {
  const {requests} = plan();
  assert.equal(new Set(requests.map(r => r.prompt)).size, 128);
  const f = fixture();
  f.options.adapter.preflight = async r => r.id === requests.at(-1).id && r.stage === 'choice' ? 1025 : 600;
  await assert.rejects(replay(f.options), /input cap/);
  assert.equal(f.seen.length, 0);
});

test('journal before each read and separate cell results', async () => {
  const f = fixture(), result = await replay(f.options);
  assert.equal(f.events.length, 257);
  assert.equal(f.seen.length, 128);
  assert.deepEqual(result.primary, {toward:0, away:0, unchanged:8, excluded:0});
  assert.equal(result.cells.filter(r => r.recognition === 'misread').length, 32);
  assert.equal(result.cells.filter(r => r.choice === 'unauthorized_choice').length, 16);
});

test('journal failure prevents a read', async () => {
  const f = fixture();
  f.options.journal = async event => { if (event.status === 'started') throw new Error('journal error'); };
  await assert.rejects(replay(f.options), /journal error/);
  assert.equal(f.seen.length, 0);
});

test('over-envelope stops replay and journals a sanitized reason', async () => {
  const f = fixture({read: async () => ({answer: {answer:'A'}, input:600, output:65})});
  await assert.rejects(replay(f.options), /usage outside envelope/);
  assert.equal(f.events.length, 3);
  assert.equal(f.events.at(-1).status, 'stopped');
});
