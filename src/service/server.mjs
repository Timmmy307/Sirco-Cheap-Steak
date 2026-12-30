import http from 'node:http';
import fs from 'node:fs';
import { resolve,dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { randomUUID,timingSafeEqual } from 'node:crypto';
import { inspect,isMove,START } from './engine.mjs';
import { PACE_OPTIONS,getPace,presentationPace,CLOCK_RESERVE_MS } from './pacing.mjs';
import {STYLES,getStyle} from './styles.mjs';
import {eventFor,postgameReview} from './review.mjs';
const here=dirname(fileURLToPath(import.meta.url));
const root=resolve(here,'../..');
const port=Number(process.env.PORT??8766);
const binary=resolve(process.env.ENGINE_BIN||resolve(root,'build','sirco-cheap-steak'));
if(!fs.existsSync(binary))throw new Error('Build the engine before starting the service');
const engineIdentity=(await inspect(binary,[])).engineId;
// The historical rating profiles apply only to the baseline executable.
const experimentalEngine=engineIdentity!=='Sirco Cheap Steak 0.3.2';

const stateFile=resolve(process.env.STATE_FILE||resolve(root,'data','state.json'));
const apiKey=process.env.BOT_API_KEY||'';
const configs=JSON.parse(fs.readFileSync(resolve(here,'profiles.json'),'utf8')).profiles;
const state=fs.existsSync(stateFile)?JSON.parse(fs.readFileSync(stateFile,'utf8')):{schema:1,matches:{},ratings:{}};
if(state.schema!==1)throw new Error('Unsupported state schema');
fs.mkdirSync(dirname(stateFile),{recursive:true});
const activeLocks=new Set();
const botPhases=new Map();
let jobs=0;
const maxJobs=4;
const now=()=>Date.now();
function save(){const temp=stateFile+'.tmp';fs.writeFileSync(temp,JSON.stringify(state,null,2)+'\n',{mode:0o600});fs.renameSync(temp,stateFile);}
function error(status,message){const e=new Error(message);e.status=status;throw e;}
function reply(res,code,body){res.writeHead(code,{'content-type':'application/json; charset=utf-8','cache-control':'no-store','x-content-type-options':'nosniff'});res.end(JSON.stringify(body));}
function keyOK(req){if(!apiKey)return true;const v=Buffer.from(String(req.headers['x-api-key']||''));const k=Buffer.from(apiKey);return v.length===k.length&&timingSafeEqual(v,k);}
async function body(req){let s='';for await(const c of req){s+=c;if(s.length>65536)error(413,'Request too large');}try{const x=JSON.parse(s||'{}');if(!x||typeof x!=='object'||Array.isArray(x))error(400,'Expected object');return x;}catch(e){error(400,'Invalid JSON object');}}
function minute(s){const [h,m]=s.split(':').map(Number);return h*60+m;}
function available(profile,date=new Date()){
 const t=date.getUTCHours()*60+date.getUTCMinutes();
 return profile.scheduleUtc.some(w=>w.days.includes(date.getUTCDay())&&t>=minute(w.start)&&t<minute(w.end));
}
function config(id){const p=configs.find(x=>x.id===id);if(!p)error(404,'Unknown bot');return p;}
function rating(p){
 if(experimentalEngine)return {estimate:null,games:0,wins:0,losses:0,draws:0,source:'Experimental engine; independent calibration not established'};
 const r=state.ratings[p.id]||{estimate:p.rating,games:0,wins:0,losses:0,draws:0};
 return {...r,source:r.games?'local reference matches (provisional)':p.ratingSource};
}
function activeCount(id){return Object.values(state.matches).filter(m=>m.bot.id===id&&m.status==='active').length;}
function bots(){
 return configs.map(p=>({id:p.id,name:experimentalEngine?p.name+' — experimental':p.name,kind:'bot',isBot:true,disclosed:true,engineId:engineIdentity,experimental:experimentalEngine,
  rating:rating(p),searchDepth:p.searchDepth,availability:{scheduled:available(p),active:activeCount(p.id),capacity:p.capacity,timezone:'UTC',windows:p.scheduleUtc}}));
}
function find(id){const m=state.matches[id];if(!m)error(404,'Unknown match');return m;}
function remaining(m,t=now()){
 const c={...m.clocks};if(m.status==='active')c[m.side]=Math.max(0,c[m.side]-Math.max(0,t-m.turnStartedAt));return c;
}
function view(m){return {...m,clocks:remaining(m),serverNow:now(),thinking:activeLocks.has(m.id),botPhase:botPhases.get(m.id)||null};}
function other(c){return c==='white'?'black':'white';}
function resultFor(winner){return winner==='white'?'1-0':winner==='black'?'0-1':'1/2-1/2';}
function finish(m,winner,reason,at=now()){
 if(m.status!=='active')return;
 m.clocks=remaining(m,at);m.status='completed';m.winner=winner;m.result=resultFor(winner);m.reason=reason;m.endedAt=at;
 if(!experimentalEngine&&m.rated&&reason!=='safety-ply-cap'&&Number.isFinite(m.opponent.referenceRating)){
   const p=config(m.bot.id);const r=state.ratings[p.id]||{estimate:p.rating??m.opponent.referenceRating,games:0,wins:0,losses:0,draws:0};
   const score=winner===null?.5:winner===m.bot.color?1:0;
   const expected=1/(1+10**((m.opponent.referenceRating-r.estimate)/400));
   const previous=r.estimate;r.estimate+=32*(score-expected);r.games++;
   if(score===1)r.wins++;else if(score===0)r.losses++;else r.draws++;
   m.ratingUpdate={before:previous,after:r.estimate,score,reference:m.opponent.referenceRating,k:32};
   state.ratings[p.id]=r;
 }
 save();
}
function flag(m,at=now()){
 if(m.status==='active'&&remaining(m,at)[m.side]<=0){finish(m,other(m.side),'time-forfeit',at);return true;}return false;
}
function positionKey(fen){return fen.split(' ').slice(0,4).join(' ');}
async function engine(moves,opts=null){if(jobs>=maxJobs)error(429,'Engine capacity busy; retry while your clock runs');jobs++;try{return await inspect(binary,moves,opts);}finally{jobs--;}}
async function play(m,move,received,search=null){
 if(!m.legal.includes(move))error(400,'Illegal move');
 // Charge the side that moved for real elapsed time until it supplied a legal move.
 if(flag(m,received))return;
 const prev=remaining(m,received);const side=m.side;
 const nextMoves=[...m.moves,move];const next=await engine(nextMoves);
 if(m.status!=='active')return;
 m.clocks=prev;m.clocks[side]+=m.incrementMs;m.moves=nextMoves;
 m.moveLog.push({ply:nextMoves.length,side,move,positionAfter:next.fen,events:eventFor(m.fen,next.fen,move,next.check),actualTurnMs:Math.max(0,received-m.turnStartedAt),remainingMs:m.clocks[side],search});
 m.fen=next.fen;m.side=next.side;m.legal=next.legal;m.check=next.check;m.turnStartedAt=now();
 const key=positionKey(next.fen);m.repetitions[key]=(m.repetitions[key]||0)+1;
 if(next.legal.length===0)finish(m,next.check?other(next.side):null,next.check?'checkmate':'stalemate');
 else if(next.insufficient)finish(m,null,'insufficient-material');
 else if(next.halfmove>=100)finish(m,null,'50-move-claim');
 else if(m.repetitions[key]>=3)finish(m,null,'threefold-repetition');
 else if(m.moves.length>=1000)finish(m,null,'safety-ply-cap');
 save();
}
async function locked(m,fn){
 if(activeLocks.has(m.id))error(409,'Match is busy');activeLocks.add(m.id);
 try{return await fn();}finally{activeLocks.delete(m.id);botPhases.delete(m.id);}
}
async function route(req,res){
 const u=new URL(req.url,'http://127.0.0.1');const pathname=u.pathname;
 if(!keyOK(req))error(401,'Missing or invalid API key');
 if(req.method==='GET'&&pathname==='/'){
  const page=fs.readFileSync(resolve(root,'web','index.html'));res.writeHead(200,{'content-type':'text/html; charset=utf-8','cache-control':'no-store'});res.end(page);return;
 }
 if(req.method==='GET'&&pathname==='/v1/health')return reply(res,200,{status:'ok',engine:'Sirco Cheap Steak',engineId:engineIdentity,experimental:experimentalEngine,service:'disclosed-bot-service',activeEngineJobs:jobs,localOnly:true});
 if(req.method==='GET'&&pathname==='/v1/bots')return reply(res,200,{bots:bots(),presentationPaces:PACE_OPTIONS,clockReserveMs:CLOCK_RESERVE_MS,styles:STYLES});
 if(req.method==='GET'&&pathname==='/v1/matches')return reply(res,200,{matches:Object.values(state.matches).map(view)});
 if(req.method==='POST'&&pathname==='/v1/matches'){
  const b=await body(req);
  if(b.acceptBotOpponent!==true)error(400,'An explicit bot-opponent acknowledgment is required');
  const p=config(b.botId);if(!available(p)||activeCount(p.id)>=p.capacity)error(409,'Bot unavailable');
  if(!['white','black'].includes(b.botColor))error(400,'botColor must be white or black');
  const base=b.baseMs??300000,inc=b.incrementMs??0;
  if(!Number.isInteger(base)||base<60000||base>3600000||!Number.isInteger(inc)||inc<0||inc>60000)error(400,'Invalid clock');
  const pace=getPace(b.paceMode??'off');if(!pace)error(400,'Unknown presentation pace');
  if(b.rated===true&&experimentalEngine)error(400,'Experimental engines do not inherit baseline ratings');
  if(b.rated===true&&pace.id!=='off')error(400,'Paced matches are unrated until separately calibrated');
  const style=getStyle(b.style??'balanced');if(!style)error(400,'Unknown strategic preference');
  if(b.rated===true&&style.id!=='balanced')error(400,'Alternate strategies are unrated until separately calibrated');
  const o=b.opponent||{};if(!['human','reference-engine'].includes(o.kind))error(400,'opponent.kind required');
  if(b.rated===true&&(o.kind!=='reference-engine'||!Number.isFinite(o.referenceRating)||o.referenceRating<100||o.referenceRating>3500))error(400,'Local rated games require a reference engine rating');
  const pos=await engine([]);
  if(activeCount(p.id)>=p.capacity)error(409,'Bot capacity filled');
  const id=randomUUID();const t=now();
  const m={id,bot:{id:p.id,name:experimentalEngine?p.name+' — experimental':p.name,isBot:true,kind:'bot',color:b.botColor,disclosed:true,engineId:engineIdentity,experimental:experimentalEngine,searchDepth:p.searchDepth,style:style.id,styleLabel:style.label},
   opponent:{kind:o.kind,referenceRating:b.rated===true?o.referenceRating:null},rated:b.rated===true,status:'active',result:null,
   paceMode:pace.id,presentationPacing:{...pace,clockReserveMs:CLOCK_RESERVE_MS,disclosed:true},
   baseMs:base,incrementMs:inc,clocks:{white:base,black:base},turnStartedAt:t,createdAt:t,
   fen:pos.fen,legal:pos.legal,side:pos.side,check:pos.check,moves:[],moveLog:[],repetitions:{[positionKey(pos.fen)]:1}};
  state.matches[id]=m;save();return reply(res,201,view(m));
 }
 const match=pathname.match(/^\/v1\/matches\/([a-f0-9-]+)(?:\/(opponent-move|bot-move|resign|review))?$/);
 if(!match)error(404,'Not found');const m=find(match[1]);const action=match[2];
 if(req.method==='GET'&&action==='review'){if(m.status!=='completed')error(409,'Review is only available after the match');return reply(res,200,postgameReview(m));}
 if(req.method==='GET'&&!action){if(!activeLocks.has(m.id))flag(m);return reply(res,200,view(m));}
 if(req.method!=='POST'||!action||action==='review')error(405,'Method not allowed');
 const b=await body(req);const received=now();
 return locked(m,async()=>{
  if(m.status!=='active'||flag(m,received))return reply(res,200,view(m));
  if(action==='resign'){finish(m,m.bot.color,'opponent-resigned',received);return reply(res,200,view(m));}
  if(action==='opponent-move'){
   if(m.side===m.bot.color)error(409,'It is the bot turn');if(!isMove(b.move))error(400,'Expected UCI move');
   await play(m,b.move,received);return reply(res,200,view(m));
  }
  if(m.side!==m.bot.color)error(409,'It is the opponent turn');
  botPhases.set(m.id,'calculating');
  const c=remaining(m,received);const result=await engine(m.moves,{...c,increment:m.incrementMs,depth:m.bot.searchDepth,style:m.bot.style??'balanced'});
  const calculated=now();
  if(flag(m,calculated))return reply(res,200,view(m));
  const pacing=await presentationPace({mode:m.paceMode??'off',turnElapsedMs:Math.max(0,calculated-m.turnStartedAt),
    remainingMs:remaining(m,calculated)[m.side],onWait:()=>botPhases.set(m.id,'presentation-pacing')});
  botPhases.set(m.id,'applying');
  await play(m,result.search.move,now(),{...result.search,presentationPacing:pacing});
  botPhases.delete(m.id);
  return reply(res,200,view(m));
 });
}
const server=http.createServer((req,res)=>{route(req,res).catch(e=>{if(!res.headersSent)reply(res,e.status||500,{error:e.status?e.message:'Service error'});else res.end();if(!e.status)console.error(e);});});
server.listen(port,'127.0.0.1',()=>console.log('Sirco disclosed-bot service: http://127.0.0.1:'+server.address().port));
setInterval(()=>{for(const m of Object.values(state.matches))if(m.status==='active'&&!activeLocks.has(m.id))flag(m);},1000).unref();
