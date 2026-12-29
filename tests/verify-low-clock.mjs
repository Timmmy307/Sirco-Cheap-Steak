/** Actual 5+0 deadline safety check, not a game benchmark. Takes about five minutes. */
import assert from 'node:assert/strict';
import {writeFile,mkdir} from 'node:fs/promises';
const port=Number(process.argv[2]||8766);
if(!Number.isInteger(port)||port<1||port>65535)throw Error('Invalid loopback port');
const root='http://127.0.0.1:'+port;
async function req(p,b){
 const res=await fetch(root+p,{method:b===undefined?'GET':'POST',headers:{'content-type':'application/json'},body:b===undefined?undefined:JSON.stringify(b)});const j=await res.json();if(!res.ok)throw Error(j.error);return j;
}
const m=await req('/v1/matches',{botId:'cheap-steak',botColor:'white',opponent:{kind:'reference-engine'},acceptBotOpponent:true,baseMs:300000,incrementMs:0,paceMode:'6s',rated:false});
const path='/v1/matches/'+m.id;
console.log('Real 5+0 clock safety verification started:',m.id);
while(true){const s=await req(path);if(s.status!=='active')throw Error('Flagged before test');if(s.clocks.white<=2200)break;await new Promise(r=>setTimeout(r,Math.min(5000,Math.max(1,s.clocks.white-2200))));}
const before=await req(path);console.log('Clock before request:',before.clocks.white);
const after=await req(path+'/bot-move',{});
assert.equal(after.moves.length,1);const row=after.moveLog[0];assert.equal(row.search.presentationPacing.actualWaitMs,0);assert(after.clocks.white>0);
const completed=await req(path+'/resign',{});
const result={method:'Real 5+0 match; actual clock allowed to run to approximately 2.2 seconds before one unrestricted bot move. Not a complete reference match. No clock acceleration.',clockBeforeMs:before.clocks.white,clockAfterMs:row.remainingMs,actualTurnMs:row.actualTurnMs,searchResponseMs:row.search.actualSearchResponseMs,presentationPacing:row.search.presentationPacing,move:row.move,outcome:completed.reason,passed:true};
await mkdir('data/test-results/high-strength',{recursive:true});await writeFile('data/test-results/high-strength/low-clock-result.json',JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result,null,2));
