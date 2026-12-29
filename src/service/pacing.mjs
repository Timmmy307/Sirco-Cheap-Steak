// Fixed, disclosed presentation pacing. It never changes move selection or search.
// The real game clock continues running, and the wait is separately recorded.
// Presentation delay has a separate budget so it cannot monopolize a short clock.
import { setTimeout as sleep } from 'node:timers/promises';
import { performance } from 'node:perf_hooks';
export const PACE_OPTIONS = Object.freeze([
  Object.freeze({id:'off', minimumTurnMs:0, label:'No presentation pacing'}),
  Object.freeze({id:'3s', minimumTurnMs:3000, label:'3-second AI presentation target'}),
  Object.freeze({id:'6s', minimumTurnMs:6000, label:'6-second AI presentation target'}),
]);
export const CLOCK_RESERVE_MS=3000;
export const MAX_PRESENTATION_FRACTION=1/16;
export function getPace(id) {
  return PACE_OPTIONS.find(p=>p.id===id) || null;
}
export function planPresentationWait({mode,turnElapsedMs,remainingMs}) {
  const minimum=getPace(mode)?.minimumTurnMs;
  if(minimum===undefined)throw new Error('Unsupported presentation pace');
  if(!Number.isFinite(turnElapsedMs)||!Number.isFinite(remainingMs))throw new Error('Invalid clock');
  const plannedWaitMs=Math.max(0,Math.floor(Math.min(minimum-turnElapsedMs,remainingMs-CLOCK_RESERVE_MS,remainingMs*MAX_PRESENTATION_FRACTION)));
  return {mode,minimumTurnMs:minimum,clockReserveMs:CLOCK_RESERVE_MS,maxClockFraction:MAX_PRESENTATION_FRACTION,plannedWaitMs};
}
export async function presentationPace({mode,turnElapsedMs,remainingMs,onWait}) {
  const plan=planPresentationWait({mode,turnElapsedMs,remainingMs});
  const {plannedWaitMs}=plan;
  const start=performance.now();
  if(plannedWaitMs>0){onWait?.();await sleep(plannedWaitMs);}
  return {...plan,actualWaitMs:plannedWaitMs>0?Math.round((performance.now()-start)*100)/100:0};
}
