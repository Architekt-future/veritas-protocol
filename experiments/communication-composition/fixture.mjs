import { pathToFileURL } from 'node:url';

const N = 4;
const meanings = Array.from({length: N*N}, (_, i) => [Math.floor(i/N), i%N]);
const key = (pair) => pair.join(':');

function generator(seed) {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 2**32;
  };
}

function shuffle(xs, rng) {
  const out = [...xs];
  for (let i = out.length-1; i > 0; i--) {
    const j = Math.floor(rng() * (i+1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

export function fixture(seed, fold) {
  if (!Number.isInteger(fold) || fold < 0 || fold >= N) throw new RangeError('fold');
  const rng = generator(seed);
  const nonce = (i) => 'q' + ((seed * 101 + i * 31 + 19) >>> 0).toString(36);
  const pool = shuffle(Array.from({length: 2*N}, (_, i) => nonce(i)), rng);
  const alpha = pool.slice(0, N);
  const beta = pool.slice(N);
  const words = shuffle(meanings.map(([a, b]) => [alpha[a], beta[b]]), rng);
  const teach = [], holdout = [];
  for (const [i, [a,b]] of meanings.entries()) {
    const row = {meaning: [a,b], compositional: [alpha[a], beta[b]], holistic: words[i]};
    (b === (a+fold)%N ? holdout : teach).push(row);
  }
  const transfer = shuffle(holdout, rng);
  const shift = 1 + Math.floor(rng() * (N-1));
  return {
    teach: shuffle(teach, rng), transfer,
    shuffled: transfer.map((row, i) => ({...row,
      compositional: transfer[(i+shift)%N].compositional})),
    choices: shuffle(holdout.map(row => row.meaning), rng),
  };
}

export function lookup(teach, field) {
  const map = new Map(teach.map(row => [key(row[field]), row.meaning]));
  return msg => map.get(key(msg)) ?? null;
}

export function factor(teach) {
  const maps = [new Map(), new Map()];
  for (const row of teach) {
    for (const j of [0,1]) {
      const symbol = row.compositional[j];
      if (maps[j].has(symbol) && maps[j].get(symbol) !== row.meaning[j]) {
        throw new Error('inconsistent factor');
      }
      maps[j].set(symbol,row.meaning[j]);
    }
  }
  return msg => {
    const decoded = maps.map((m,i) => m.get(msg[i]));
    return decoded.every(Number.isInteger) ? decoded : null;
  };
}

export function score(rows, field, decode) {
  const ok = rows.map(row => {
    const pred = decode(row[field]);
    return pred != null && key(pred) === key(row.meaning);
  });
  return {correct: ok.filter(Boolean).length, total: ok.length};
}

export function audit() {
  const totals = {};
  const add = (name, s) => {
    totals[name] ??= {correct:0,total:0};
    totals[name].correct += s.correct;
    totals[name].total += s.total;
  };
  for (let seed = 1; seed <= 32; seed++) {
    for (let fold=0; fold<N; fold++) {
      const {teach,transfer,shuffled,choices} = fixture(seed,fold);
      const whole = lookup(teach,'holistic');
      const wholeOnFactors = lookup(teach,'compositional');
      const parts = factor(teach);
      const fixedGuess = () => choices[0];
      add('lookup_seen', score(teach,'holistic',whole));
      add('lookup_unseen_abstain', score(transfer,'holistic',whole));
      add('lookup_unseen_forced_choice', score(transfer,'holistic',m => whole(m) ?? fixedGuess()));
      add('factor_seen', score(teach,'compositional',parts));
      add('factor_unseen', score(transfer,'compositional',parts));
      add('lookup_unseen_same_messages', score(transfer,'compositional',wholeOnFactors));
      add('factor_unseen_wrong_signal', score(shuffled,'compositional',parts));
      add('no_signal_forced_choice', score(transfer,'compositional',fixedGuess));
    }
  }
  return totals;
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  console.log(JSON.stringify(audit(), null, 2));
}
