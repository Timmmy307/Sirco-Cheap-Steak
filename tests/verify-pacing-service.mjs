/** Run against a local test service with free depth-1 capacity. Actual 5+0 one-move checks. */
import assert from 'node:assert/strict';
import {performance} from 'node:perf_hooks';
import {writeFile,mkdir} from 'node:fs/promises';
const port=Number(process.argv[2]||8766);
if(!Number.isInteger(port)||port<1||port>65535)throw Error('Invalid loopback port');
const root='http://127.0.0.1:'+port;
async function req(p,b){
 const r=await fetch(root+p,{method:b===undefined?'GET':'POST',headers:{'content-type':'application/json'},body:b===undefined?undefined:JSON.stringify(b)});return {status:r.status,data:await r.json()};
}
const body={botId:'cheap-steak-novice',botColor:'white',opponent:{kind:'human'},acceptBotOpponent:true,baseMs:300000,incrementMs:0};
const result={method:'Real 5+0 service smoke tests; first move only then opponent resignation. No clock acceleration.',checks:[],modes:[]};
for(const [name,b,code] of [
 ['Missing AI acknowledgment',{...body,acceptBotOpponent:false},400],
 ['Invalid pace',{...body,paceMode:'random'},400],
 ['Paced reference match cannot update unpaced rating',{...body,paceMode:'3s',rated:true,opponent:{kind:'reference-engine',referenceRating:1320}},400]
]){
 const r=await req('/v1/matches',b);assert.equal(r.status,code);result.checks.push({name,passed:true,httpStatus:r.status});
}
for(const mode of ['off','3s','6s']){
 const r=await req('/v1/matches',{...body,paceMode:mode});assert.equal(r.status,201);assert.equal(r.data.paceMode,mode);
 const path='/v1/matches/'+r.data.id;
 const start=performance.now();const task=req(path+'/bot-move',{});
 let phase=null;
 if(mode!=='off'){await new Promise(r=>setTimeout(r,350));phase=(await req(path)).data.botPhase;assert.equal(phase,'presentation-pacing');}
 const response=await task;assert.equal(response.status,200);const m=response.data;assert.equal(m.moves.length,1);assert.equal(m.bot.isBot,true);assert.equal(m.bot.disclosed,true);
 const row=m.moveLog[0], timing=row.search.presentationPacing;
 assert.equal(timing.mode,mode);assert.equal(row.remainingMs,300000-row.actualTurnMs);
 if(mode==='off')assert.equal(timing.actualWaitMs,0);
 else assert(row.actualTurnMs>=Number(mode[0])*1000-20);
 result.modes.push({mode,phaseObserved:phase,move:row.move,actualTurnMs:row.actualTurnMs,searchResponseMs:row.search.actualSearchResponseMs,presentationPacing:timing,requestMs:performance.now()-start,clockLeftMs:row.remainingMs});
 const last=await req(path+'/resign',{});assert.equal(last.data.status,'completed');
}
await mkdir('data/test-results/pacing',{recursive:true});await writeFile('data/test-results/pacing/smoke-results.json',JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result,null,2));
