/** Pure arithmetic boundary checks; no game clock is mocked or accelerated. */
import assert from 'node:assert/strict';
import { getPace,PACE_OPTIONS,planPresentationWait } from '../src/service/pacing.mjs';
assert.equal(getPace('off').minimumTurnMs,0);
assert.equal(getPace('3s').minimumTurnMs,3000);
assert.equal(getPace('6s').minimumTurnMs,6000);
assert.equal(getPace('random'),null);
assert.equal(PACE_OPTIONS.length,3);
const plan=(mode,turnElapsedMs,remainingMs)=>planPresentationWait({mode,turnElapsedMs,remainingMs}).plannedWaitMs;
assert.equal(plan('3s',200,300000),2800);
assert.equal(plan('3s',3500,100000),0);
assert.equal(plan('off',0,300000),0);
assert.equal(plan('6s',25,5000),312);
assert.equal(plan('3s',0,16000),1000);
assert.equal(plan('6s',0,16000),1000);
assert.equal(plan('6s',0,96000),6000);
assert.equal(plan('6s',25,1500),0);
assert.equal(plan('6s',25,0),0);
console.log('14 pacing configuration and arithmetic boundary checks passed.');
