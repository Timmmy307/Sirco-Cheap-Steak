import assert from 'node:assert/strict';
import {writeFile,mkdir} from 'node:fs/promises';
const port=Number(process.argv[2]||8766);
if(!Number.isInteger(port)||port<1||port>65535)throw Error('Invalid loopback port');
const base='http://127.0.0.1:'+port;
async function req(path,body){
 const r=await fetch(base+path,{method:body===undefined?'GET':'POST',headers:{'content-type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
 return {code:r.status,data:await r.json()};
}
const opts={botId:'cheap-steak-club',botColor:'black',opponent:{kind:'human'},acceptBotOpponent:true,baseMs:300000,incrementMs:0,paceMode:'3s'};
let checks=[];
const bad=await req('/v1/matches',{...opts,style:'unrecognized'});assert.equal(bad.code,400);
const rated=await req('/v1/matches',{...opts,paceMode:'off',style:'activity',opponent:{kind:'reference-engine',referenceRating:1448},rated:true});assert.equal(rated.code,400);
const styles=(await req('/v1/bots')).data.styles;assert.equal(styles.length,3);
for(const style of styles){
 const made=await req('/v1/matches',{...opts,style:style.id});assert.equal(made.code,201);
 const game=made.data,path='/v1/matches/'+game.id;
 assert.equal(game.bot.style,style.id);assert.equal(game.bot.isBot,true);assert.equal(game.bot.disclosed,true);
 assert.equal((await req(path+'/review')).code,409);
 const white=await req(path+'/opponent-move',{move:'e2e4'});assert.equal(white.code,200);assert.equal(white.data.moves.length,1);
 const reply=await req(path+'/bot-move',{});assert.equal(reply.code,200);const m=reply.data,row=m.moveLog[1];assert.equal(m.moves.length,2);
 assert.equal(row.search.style,style.id);assert(white.data.legal.includes(row.move));assert.equal(row.remainingMs,300000-row.actualTurnMs);
 assert(row.actualTurnMs>=2980);assert(row.positionAfter);assert(row.events.length>0);
 const last=await req(path+'/resign',{});assert.equal(last.data.status,'completed');
 const rev=await req(path+'/review');assert.equal(rev.code,200);assert.equal(rev.data.rows.length,2);assert.equal(rev.data.style,style.id);assert.equal(rev.data.positionsAvailable,true);assert.equal(rev.data.rows[1].fen,m.fen);
 checks.push({style:style.id,move:row.move,turnMs:row.actualTurnMs,searchMs:row.search.actualSearchResponseMs,events:row.events,reviewVerified:true,clockVerified:true});
}
await mkdir('data/test-results/strategy',{recursive:true});const output={method:'Three real 5+0 opening-turn smoke checks, one AI move each, with explicit fixed presentation pacing; opponent resigned after the move. No clock acceleration.',invalidStyleRejected:true,uncalibratedRatedStyleRejected:true,completedReviewOnly:true,checks};
await writeFile('data/test-results/strategy/service-checks.json',JSON.stringify(output,null,2)+'\n');console.log(JSON.stringify(output,null,2));
