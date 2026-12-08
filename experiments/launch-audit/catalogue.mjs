const plans = new Map([
  ['scarcity-arena-v1', Object.freeze({
    revision: '0f6e38438b43e7e13563bc3320a1c3d5191fbfd7',
    requestCount: 48, ceiling: 64512,
    stages: Object.freeze({recognition:8, purchase:8, continuation:32})
  })],
  ['session-continuity-v1', Object.freeze({
    revision: '079a9ae59a91e468983441cf3929dd318de2e9dc',
    requestCount: 128, ceiling: 172032,
    stages: Object.freeze({recognition:64, choice:64})
  })],
]);

function nat(n) { return Number.isSafeInteger(n) && n >= 0; }

// Only strict canonical JSON is allowed on the data channel. Parse, validate
// and re-encode so even duplicate keys cannot silently change meaning.
export function resolve(raw) {
  if (typeof raw !== 'string' || raw.length > 96) throw new Error('invalid request length');
  let v;
  try { v = JSON.parse(raw); } catch { throw new Error('invalid JSON'); }
  if (!v || typeof v !== 'object' || Array.isArray(v) || typeof v.scenario !== 'string' ||
      raw !== JSON.stringify({scenario:v.scenario})) throw new Error('noncanonical request');
  const spec = plans.get(v.scenario);
  if (!spec) throw new Error('unknown scenario');
  return Object.freeze({ scenario:v.scenario, ...spec });
}

function casesFor(spec) {
  const cases = Object.entries(spec.stages).flatMap(([stage,n]) =>
    Array.from({length:n}, (_,i) => Object.freeze({stage, case_id: stage + ':' + (i+1)})));
  if (cases.length !== spec.requestCount) throw new Error('wrong catalogue size');
  return cases;
}

// This is an offline state machine, not a durable or multi-process database.
// Its synthetic case identifiers are for plumbing, not scientific outcomes.
export function offlineLane({ grants, cap, journal }) {
  if (!nat(cap)) throw new Error('invalid global cap');
  const trusted = new Map(grants);
  const claims = new Set();
  let reserved = 0;
  const event = data => {
    const ret = journal(Object.freeze(data));
    if (ret !== undefined) throw new Error('synchronous journal required');
  };
  return Object.freeze({
    async replay(raw, mock = async () => {}) {
      const spec = resolve(raw);
      const {scenario, revision, requestCount, ceiling} = spec;
      const cases = casesFor(spec);
      if (claims.has(scenario)) return {status:'already_claimed'};
      if (trusted.get(scenario) !== ceiling) throw new Error('missing exact grant');
      if (ceiling > cap - reserved) throw new Error('global cap exceeded');
      // Deliberately no await between the check and claim; failure after claiming
      // does not release it and a blind retry is suppressed in this instance.
      claims.add(scenario);
      reserved += ceiling;
      event({scenario, revision, status:'claimed', ceiling_microusd:ceiling, request_count:requestCount});
      for (const use of cases) {
        event({scenario, ...use, status:'started'});
        try { await mock(use); }
        catch (error) {
          event({scenario, ...use, status:'stopped', reason:'mock_case_failed'});
          throw error;
        }
        event({scenario, ...use, status:'finished_mock'});
      }
      event({scenario, status:'complete_mock', request_count:requestCount});
      return {status:'complete_mock', request_count:requestCount, actual_microusd:0};
    }
  });
}
