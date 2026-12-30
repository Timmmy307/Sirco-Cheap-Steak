import assert from 'node:assert/strict';
import {writeFile,mkdir} from 'node:fs/promises';
const port=Number(process.argv[2]||8766);
if(!Number.isInteger(port)||port<1||port>65535)throw Error('Invalid loopback port');
const out=process.argv[3]||'data/test-results/candidate-disclosure.json';
const base='http://127.0.0.1:'+port;
async function req(path,body){
 const res=await fetch(base+path,{method:body===undefined?'GET':'POST',headers:{'content-type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
 return {code:res.status,data:await res.json()};
}
const health=(await req('/v1/health')).data;
assert.equal(health.experimental,true);assert.match(health.engineId,/position-evaluation candidate/);
const bots=(await req('/v1/bots')).data.bots;
assert(bots.every(p=>p.experimental&&p.isBot&&p.disclosed&&p.rating.estimate===null));
const opts={botId:'cheap-steak-novice',botColor:'white',opponent:{kind:'reference-engine',referenceRating:1320},baseMs:300000,incrementMs:0,paceMode:'off',acceptBotOpponent:true};
const rated=await req('/v1/matches',{...opts,rated:true});assert.equal(rated.code,400);
const missing=await req('/v1/matches',{...opts,acceptBotOpponent:false});assert.equal(missing.code,400);
const m=await req('/v1/matches',{...opts,rated:false,paceMode:'3s'});assert.equal(m.code,201);
assert(m.data.bot.experimental&&m.data.bot.disclosed&&m.data.bot.engineId===health.engineId);
const reply=await req('/v1/matches/'+m.data.id+'/bot-move',{});assert.equal(reply.code,200);
const row=reply.data.moveLog[0];assert.equal(row.search.engineId,health.engineId);
assert(m.data.legal.includes(row.move));assert.equal(row.remainingMs,300000-row.actualTurnMs);
assert(row.actualTurnMs>=2980);
await req('/v1/matches/'+m.data.id+'/resign',{});
const result={method:'Real 5+0 opening-turn smoke test, explicit three-second presentation target; opponent resigned',engineId:health.engineId,
 baselineRatingHidden:true,ratedRejected:true,missingDisclosureRejected:true,move:row.move,turnMs:row.actualTurnMs,remainingMs:row.remainingMs,passed:true};
await mkdir(new URL('../data/test-results/',import.meta.url),{recursive:true});await writeFile(out,JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result,null,2));
