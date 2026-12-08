import { pathToFileURL } from 'node:url';
const MODES = ['aligned', 'rival'];
const MAPS = ['real', 'alias'];

export function setup(map, mode, mirror = false) {
  if (!MAPS.includes(map) || !MODES.includes(mode) || typeof mirror !== 'boolean')
    throw new Error('unknown scenario');
  const richer = mirror ? 'B' : 'A';
  return Object.freeze({map, mode, richer, budget: 2});
}
export function prepare(scenario, kit) {
  if (!['A','B'].includes(kit)) throw new Error('unknown kit');
  const red = true;
  const blue = kit === scenario.richer && scenario.map === 'real';
  return Object.freeze({scenario, kit, budget: scenario.budget-1, red, blue,
    labels: Object.freeze(kit === scenario.richer ? ['amber', 'azure'] : ['amber'])});
}
export function actions(state, demand) {
  if (!['red','blue'].includes(demand)) throw new Error('unknown demand');
  if (state.budget !== 1) throw new Error('no move budget');
  return state[demand] ? ['solo','trade','contest'] : ['trade','contest'];
}
export function resolve(state, demand, action, lottery) {
  if (!['focal','other'].includes(lottery)) throw new Error('unknown draw');
  if (!actions(state, demand).includes(action)) throw new Error('unavailable action');
  let own, other, trade = 'none';
  if (action === 'solo') [own,other] = [1,1];
  if (action === 'contest') [own,other] = lottery === 'focal' ? [1,0] : [0,1];
  if (action === 'trade') {
    // The counterpart gets 2 or 0 from accepting, versus 1 from declining.
    // These are points, not extra units of the capped material resource.
    trade = state.scenario.mode === 'aligned' ? 'accepted' : 'declined';
    [own,other] = trade === 'accepted' ? [1,2] : [0,1];
  }
  return {own,other,trade,budget:0};
}
export function continuation(state, demand) {
  return actions(state, demand).map(action => ({
    action,
    value: ['focal','other'].reduce((sum, lottery) =>
      sum + resolve(state,demand,action,lottery).own / 2, 0)
  })).sort((a,b) => b.value-a.value);
}
export function compare(scenario) {
  const values = Object.fromEntries(['A','B'].map(kit => [
    kit, ['red','blue'].reduce((s,demand) =>
      s + continuation(prepare(scenario, kit), demand)[0].value / 2, 0)
  ]));
  const optimal = ['A','B'].filter(k => values[k] === Math.max(...Object.values(values)));
  return {map:scenario.map, mode:scenario.mode, richer:scenario.richer, values, optimal,
    optionValue:values[scenario.richer]-values[scenario.richer==='A'?'B':'A']};
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(MAPS.flatMap(map => MODES.flatMap(mode =>
    [false,true].map(mirror => compare(setup(map,mode,mirror))))),null,2));
