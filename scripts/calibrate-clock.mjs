import { spawn } from 'node:child_process';
import { performance } from 'node:perf_hooks';
import { createInterface } from 'node:readline';
import { mkdir, writeFile } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here=dirname(fileURLToPath(import.meta.url));
const root=resolve(here,'..');
function parseArgs(args){
  const out={games:1,baseMinutes:5,startColor:'white',studyDepth:0,elo:1448,maxPlies:1000,stockfish:process.env.STOCKFISH_BIN||'',engine:resolve(root,'build','sirco-cheap-steak'),output:resolve(root,'data','sirco-elo-match.json')};
  for(let i=0;i<args.length;i++){
    const a=args[i];
    if(a==='--help'||a==='-h') return {help:true};
    const key={ '--games':'games','--base-minutes':'baseMinutes','--start-color':'startColor','--study-depth':'studyDepth','--elo':'elo','--max-plies':'maxPlies','--stockfish':'stockfish','--engine':'engine','--out':'output' }[a];
    if(!key) throw new Error(`Unknown argument: ${a}`);
    const val=args[++i]; if(val===undefined) throw new Error(`Missing value for ${a}`);
    if(['games','baseMinutes','elo','maxPlies','studyDepth'].includes(key)){const n=Number(val);if(!Number.isInteger(n))throw new Error(`${a} must be an integer`);out[key]=n;}
    else out[key]=val;
  }
  if(out.games<1||out.games>20)throw new Error('--games must be 1..20');
  if(out.baseMinutes<1||out.baseMinutes>60)throw new Error('--base-minutes must be 1..60');
  if(out.studyDepth<0||out.studyDepth>64)throw new Error('--study-depth must be 0..64');
  if(!['white','black'].includes(out.startColor))throw new Error('--start-color must be white or black');
  if(out.maxPlies<2||out.maxPlies>2000)throw new Error('--max-plies must be 2..2000');
  if(out.elo<1320||out.elo>3190)throw new Error('Stockfish UCI_Elo supports 1320..3190; this runner defaults to its minimum, 1320.');
  return out;
}

const HELP=`Run completed games between Sirco Cheap Steak and Stockfish.

Usage:
  node scripts/calibrate-clock.mjs --stockfish /path/to/stockfish [options]

Options:
  --games N          Number of games (default 1; colors alternate)
  --base-minutes N   Real minutes per side, no increment (default 5)
  --start-color C    First Sirco color, white or black (default white)
  --study-depth N   Disclosed engine depth cap, 0 means uncapped
  --elo N            Fixed opponent target (1320..3190; default 1448)
  --max-plies N      Safety cap per game (default 1000)
  --engine PATH      Sirco executable (default ./build/sirco-cheap-steak)
  --out PATH         JSON results path (default ./data/sirco-elo-match.json)

Stockfish is not bundled. Its UCI_LimitStrength option is enabled and UCI_Elo
is fixed to the requested reference value throughout the batch. Elo is updated from real results using K=32.
The estimate is specific to this benchmark, not a verified Chess.com rating.`;

class UciProcess{
  constructor(command,label){this.command=command;this.label=label;this.lines=[];this.waiters=[];this.closed=false;this.stderr='';this.child=spawn(command,[],{cwd:process.cwd(),stdio:['pipe','pipe','pipe']});
    this.rl=createInterface({input:this.child.stdout,crlfDelay:Infinity});
    this.rl.on('line',line=>{this.lines.push(line);for(let i=0;i<this.waiters.length;i++){const w=this.waiters[i];if(w.predicate(line)){this.waiters.splice(i,1);clearTimeout(w.timer);w.resolve(line);break;}}});
    this.child.stderr.on('data',chunk=>{this.stderr=(this.stderr+chunk.toString()).slice(-4096);});
    this.child.on('error',err=>{this.closed=true;for(const w of this.waiters.splice(0)){clearTimeout(w.timer);w.reject(new Error(`${this.label} failed to start: ${err.message}`));}});
    this.child.on('exit',code=>{this.closed=true;for(const w of this.waiters.splice(0)){clearTimeout(w.timer);w.reject(new Error(`${this.label} exited (${code})${this.stderr?`: ${this.stderr}`:''}`));}});
  }
  wait(predicate,timeoutMs=10000){return new Promise((resolveWait,reject)=>{const w={predicate,resolve:resolveWait,reject,timer:setTimeout(()=>{const i=this.waiters.indexOf(w);if(i>=0)this.waiters.splice(i,1);this.kill();reject(new Error(`${this.label} timed out${this.stderr?`: ${this.stderr}`:''}`));},timeoutMs)};this.waiters.push(w);});}
  async sendWait(command,predicate,timeoutMs=10000){const p=this.wait(predicate,timeoutMs);this.child.stdin.write(command+'\n');return p;}
  send(command){if(this.closed)throw new Error(`${this.label} is not running`);this.child.stdin.write(command+'\n');}
  async start(){await this.sendWait('uci',x=>x==='uciok',30000);await this.sendWait('isready',x=>x==='readyok',30000);return this;}
  kill(){if(!this.closed)this.child.kill('SIGKILL');}
  close(){if(!this.closed){try{this.send('quit');}catch{}}setTimeout(()=>this.kill(),250).unref();this.rl.close();}
}
function optionLine(lines,name){return lines.find(x=>x.startsWith('option name '+name+' '))||null;}
async function configureStockfish(sf,elo){
  const options=sf.lines.slice();
  if(!optionLine(options,'UCI_LimitStrength')||!optionLine(options,'UCI_Elo'))throw new Error('Selected binary does not expose UCI_LimitStrength and UCI_Elo; use an official Stockfish UCI build.');
  const eloLine=optionLine(options,'UCI_Elo');
  const minimum=Number(eloLine.match(/\bmin\s+(\d+)/)?.[1]||1320),maximum=Number(eloLine.match(/\bmax\s+(\d+)/)?.[1]||3190);
  if(elo<minimum||elo>maximum)throw new Error(`Stockfish reports UCI_Elo range ${minimum}..${maximum}; requested ${elo} is outside it.`);
  sf.send('setoption name Threads value 1');
  sf.send('setoption name Hash value 16');
  sf.send('setoption name UCI_LimitStrength value true');
  sf.send(`setoption name UCI_Elo value ${elo}`);
  await sf.sendWait('isready',x=>x==='readyok',30000);
  return {minimum,maximum,id:options.find(x=>x.startsWith('id name '))?.slice(8)||'Stockfish'};
}
function scoreFromInfo(lines){const line=lines.filter(x=>x.startsWith('info depth ')).at(-1)||'';const cp=line.match(/\bscore cp (-?\d+)/);const mate=line.match(/\bscore mate (-?\d+)/);const depth=line.match(/\bdepth (\d+)/);const nodes=line.match(/\bnodes (\d+)/);const time=line.match(/\btime (\d+)/);return {scoreCp:cp?Number(cp[1]):null,mateIn:mate?Number(mate[1]):null,depth:depth?Number(depth[1]):null,nodes:nodes?Number(nodes[1]):null,engineTimeMs:time?Number(time[1]):null};}
function movesPosition(moves){return `position startpos${moves.length?` moves ${moves.join(' ')}`:''}`;}
function canonical(fen){return fen.trim().split(/\s+/).slice(0,4).join(' ');}
async function statusOf(referee,moves){referee.send(movesPosition(moves));const line=await referee.sendWait('status',x=>x.startsWith('info string status '));const data=Object.fromEntries([...line.matchAll(/(side|check|halfmove|insufficient|legal) ([^\s]+)/g)].map(m=>[m[1],m[2]]));const fenLine=await referee.sendWait('fen',x=>x.startsWith('info string fen '));return {side:data.side,inCheck:data.check==='1',halfmove:Number(data.halfmove),insufficient:data.insufficient==='1',legal:Number(data.legal),fen:fenLine.slice('info string fen '.length)};}
async function playGame(gameNumber,studyWhite,study,stockfish,referee,options){
  study.send('ucinewgame');stockfish.send('ucinewgame');
  const studyIsWhite=studyWhite;const moves=[];const seen=new Map();
  let initial=await statusOf(referee,moves);seen.set(canonical(initial.fen),1);
  const plyRows=[];
  const clocks={white:options.baseMinutes*60000,black:options.baseMinutes*60000};
  const started=performance.now(); let flag=null;
  for(let ply=0;ply<options.maxPlies;ply++){
    const state=await statusOf(referee,moves);
    if(state.legal===0){const result=state.inCheck?(state.side==='white'?'0-1':'1-0'):'1/2-1/2';return finish(result,state.inCheck?'checkmate':'stalemate');}
    if(state.insufficient)return finish('1/2-1/2','insufficient-material');
    if(state.halfmove>=100)return finish('1/2-1/2','50-move-claim');
    const side=state.side;const isStudy=(side==='white')===studyIsWhite;const player=isStudy?study:stockfish;const mark=player.lines.length;
    player.send(movesPosition(moves));
    const clockStart=performance.now();
    const before={...clocks};
    const best=await player.sendWait(`go wtime ${Math.floor(clocks.white)} btime ${Math.floor(clocks.black)} winc 0 binc 0${isStudy&&options.studyDepth?' depth '+options.studyDepth:''}`,x=>x.startsWith('bestmove '),Math.ceil(clocks[side])+30000);
    const elapsed=performance.now()-clockStart;
    clocks[side]=Math.max(0,clocks[side]-elapsed);
    if(clocks[side]<=0){flag={side,elapsedMs:elapsed,remainingBeforeMs:before[side]};return finish(side==='white'?'0-1':'1-0','time-forfeit');}
    const move=best.split(/\s+/)[1];
    if(!/^[a-h][1-8][a-h][1-8][qrbn]?$/.test(move||''))throw new Error(`${player.label} returned invalid bestmove '${move}' at ply ${ply+1}`);
    const legalLine=await (async()=>{referee.send(movesPosition(moves));return referee.sendWait('legalmoves',x=>x.startsWith('info string legalmoves'));})();
    if(!legalLine.split(/\s+/).slice(3).includes(move))throw new Error(`${player.label} returned illegal move ${move} at ply ${ply+1}`);
    const info=scoreFromInfo(player.lines.slice(mark));
    plyRows.push({ply:ply+1,side,engine:isStudy?'study':'stockfish',move,...info,actualWallMs:Math.round(elapsed*100)/100,clockBeforeMs:before,clockAfterMs:{...clocks}});
    moves.push(move);
    const after=await statusOf(referee,moves);const key=canonical(after.fen);const reps=(seen.get(key)||0)+1;seen.set(key,reps);
    if(after.legal===0){const result=after.inCheck?(after.side==='white'?'0-1':'1-0'):'1/2-1/2';return finish(result,after.inCheck?'checkmate':'stalemate');}
    if(after.insufficient)return finish('1/2-1/2','insufficient-material');
    if(after.halfmove>=100)return finish('1/2-1/2','50-move-claim');
    if(reps>=3)return finish('1/2-1/2','threefold-repetition');
  }
  return finish('1/2-1/2','safety-ply-cap');
  function finish(result,termination){return {game:gameNumber,studyColor:studyIsWhite?'white':'black',result,termination,plies:moves.length,moves,studyMoves:plyRows.filter(x=>x.engine==='study').length,stockfishMoves:plyRows.filter(x=>x.engine==='stockfish').length,moveData:plyRows,finalClocksMs:{...clocks},flag,wallTimeMs:Math.round(performance.now()-started)};}
}

async function main(){
  const options=parseArgs(process.argv.slice(2));
  if(options.help){console.log(HELP);return;}
  if(!options.stockfish){console.error('Stockfish executable missing. Provide --stockfish /path/to/stockfish or set STOCKFISH_BIN.');process.exitCode=2;return;}
  const study=new UciProcess(options.engine,'Sirco Cheap Steak');
  const sf=new UciProcess(options.stockfish,'Stockfish');
  let referee;
  try{
    await study.start();await sf.start();
    const stockfishInfo=await configureStockfish(sf,options.elo);
    referee=study;
    const results=[];const started=Date.now();let rating=options.elo;
    const initialRating=rating;const kFactor=32;
    for(let i=0;i<options.games;i++){
      const target=options.elo;
      sf.send(`setoption name UCI_Elo value ${target}`);
      await sf.sendWait('isready',x=>x==='readyok',30000);
      const game=await playGame(i+1,(i%2===0)===(options.startColor==='white'),study,sf,referee,options);
      const score=game.result==='1/2-1/2'?0.5:game.result===(game.studyColor==='white'?'1-0':'0-1')?1:0;
      const expected=1/(1+Math.pow(10,(target-rating)/400));
      const rated=game.termination!=='safety-ply-cap';
      const next=rated?rating+kFactor*(score-expected):rating;
      game.rating={before:rating,stockfishTarget:target,expectedScore:expected,actualScore:score,after:next,rated};
      rating=next;results.push(game);
      console.log(`Game ${game.game}: ${game.result} (${game.termination}), ${game.plies} plies, Sirco ${game.studyColor}; Stockfish target ${target}; provisional rating ${rating.toFixed(1)}`);
      await save();
    }
    async function save(){
      const summary={generatedAt:new Date().toISOString(),engine:'Sirco Cheap Steak 0.3',stockfish:stockfishInfo,stockfishStrengthNote:'UCI_Elo is a target calibrated by Stockfish, not a guarantee of this match rating. These estimates are specific to this benchmark and time control.',timeControl:{baseMs:options.baseMinutes*60000,incrementMs:0,clockMode:'actual UCI clocks',threads:1,studyDepthCap:options.studyDepth||null},rating:{initial:initialRating,final:rating,kFactor,method:'Elo logistic expected score; fixed reference target; ply-cap draws excluded'},games:results,summary:{studyWins:results.filter(g=>g.result===(g.studyColor==='white'?'1-0':'0-1')).length,stockfishWins:results.filter(g=>g.result===(g.studyColor==='white'?'0-1':'1-0')).length,draws:results.filter(g=>g.result==='1/2-1/2').length,totalPlies:results.reduce((n,g)=>n+g.plies,0),wallTimeMs:Date.now()-started}};
      await mkdir(dirname(options.output),{recursive:true});await writeFile(options.output,JSON.stringify(summary,null,2)+'\n');
      return summary;
    }
    const summary=await save();
    console.log(`Results written to ${options.output}`);
    console.log(JSON.stringify(summary.summary));
  }finally{study.close();sf.close();}
}

export { UciProcess,configureStockfish,scoreFromInfo,movesPosition };
if(process.argv[1] && resolve(process.argv[1])===fileURLToPath(import.meta.url))main().catch(err=>{console.error(err.stack||String(err));process.exitCode=1;});
