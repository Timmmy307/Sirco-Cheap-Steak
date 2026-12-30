/** Real 5+0 reference match against the disclosed, local HTTP bot service.
 * The service owns the clock, legal positions and optional presentation pacing.
 */
import { UciProcess,configureStockfish,scoreFromInfo,movesPosition } from './calibrate-clock.mjs';
import { getStyle } from '../src/service/styles.mjs';
import { performance } from 'node:perf_hooks';
import { writeFile,mkdir } from 'node:fs/promises';
import { dirname,resolve } from 'node:path';
const [portRaw,profile,eloRaw,color,pace,sfPath,output,style='balanced']=process.argv.slice(2);
const port=Number(portRaw),elo=Number(eloRaw);
if(!Number.isInteger(port)||port<1||port>65535||!['cheap-steak-novice','cheap-steak-club','cheap-steak'].includes(profile)||!['white','black'].includes(color)||!['off','3s','6s'].includes(pace)||!Number.isInteger(elo)||elo<1320||elo>3190||!sfPath||!output||!getStyle(style))
 throw Error('Usage: node scripts/paced-service-benchmark.mjs PORT BOT_ID SF_TARGET white|black off|3s|6s STOCKFISH OUT_JSON [STYLE]');
const base='http://127.0.0.1:'+port;
async function api(path,body) {
  const r=await fetch(base+path,{method:body===undefined?'GET':'POST',headers:{'content-type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
  const j=await r.json();if(!r.ok)throw Error(path+' '+r.status+': '+j.error);return j;
}
const sf=new UciProcess(resolve(sfPath),'Stockfish reference');
let match=null;
try{
 await sf.start();const sfInfo=await configureStockfish(sf,elo);
 sf.send('ucinewgame');await sf.sendWait('isready',x=>x==='readyok',30000);
 const started=performance.now();
 match=await api('/v1/matches',{botId:profile,botColor:color,acceptBotOpponent:true,opponent:{kind:'reference-engine'},rated:false,paceMode:pace,style,baseMs:300000,incrementMs:0});
 if(!match.bot.isBot||!match.bot.disclosed||match.paceMode!==pace||match.bot.style!==style)throw Error('Missing disclosed identity/pacing');
 const path='/v1/matches/'+match.id;
 const refSearch=new Map();
 console.log('Started',match.id,profile,color,'pace',pace,'style',style,'Stockfish',elo);
 while(match.status==='active'){
   const ply=match.moves.length;
   if(match.side===color){
     match=await api(path+'/bot-move',{});
   }else{
     sf.send(movesPosition(match.moves));
     const mark=sf.lines.length;
     const t=performance.now();
     const best=await sf.sendWait('go wtime '+Math.max(1,Math.floor(match.clocks.white))+' btime '+Math.max(1,Math.floor(match.clocks.black))+' winc 0 binc 0',x=>x.startsWith('bestmove '),Math.ceil(match.clocks[match.side])+30000);
     const elapsed=performance.now()-t;
     const move=best.split(/\s+/)[1];if(!match.legal.includes(move))throw Error('Reference engine returned illegal move: '+move);
     refSearch.set(ply+1,{...scoreFromInfo(sf.lines.slice(mark)),actualSearchResponseMs:Math.round(elapsed*100)/100});
     match=await api(path+'/opponent-move',{move});
   }
   if(match.status==='active'&&match.moves.length!==ply+1)throw Error('Move not applied');
   if(match.moves.length>0&&match.moves.length%20===0)console.log('Plies',match.moves.length,'clocks',Math.round(match.clocks.white/1000),Math.round(match.clocks.black/1000),'seconds');
 }
 const clocks={white:300000,black:300000};
 const rows=match.moveLog.map(row=>{
   const isBot=row.side===color,clockBeforeMs={...clocks};clocks[row.side]=row.remainingMs;
   return {ply:row.ply,side:row.side,engine:isBot?'study':'stockfish',move:row.move,
     actualWallMs:row.actualTurnMs,clockBeforeMs,clockAfterMs:{...clocks},...(isBot?row.search:refSearch.get(row.ply)),
     ...(isBot?{presentationPacing:row.search?.presentationPacing}:{}),};
 });
 const game={game:1,studyColor:color,result:match.result,termination:match.reason,plies:rows.length,moves:match.moves,moveData:rows,finalClocksMs:match.clocks,wallTimeMs:Math.round(performance.now()-started)};
 const engineId=match.moveLog.find(row=>row.search?.engineId)?.search.engineId??'Unknown UCI engine';
 const out={engine:engineId+' (local disclosed AI service)',stockfish:sfInfo,referenceTarget:elo,botId:profile,style,
   timeControl:{baseMs:300000,incrementMs:0,clockMode:'real service clocks, no acceleration',studyDepthCap:match.bot.searchDepth,paceMode:pace,presentationPacing:match.presentationPacing},games:[game],matchId:match.id};
 await mkdir(dirname(resolve(output)),{recursive:true});await writeFile(output,JSON.stringify(out,null,2)+'\n');
 console.log('Completed',game.result,game.termination,game.plies,'plies',Math.round(game.wallTimeMs/1000)+'s',output);
}finally{sf.close();}
