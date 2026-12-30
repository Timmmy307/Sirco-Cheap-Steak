import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
import { performance } from 'node:perf_hooks';
import {getStyle} from './styles.mjs';
const moveRE=/^[a-h][1-8][a-h][1-8][qrbn]?$/;
export function isMove(s){return typeof s==='string'&&moveRE.test(s);}
export const START='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
class UCI {
  constructor(binary){
    this.proc=spawn(binary,[],{stdio:['pipe','pipe','pipe']});
    this.lines=[];this.waiter=null;this.dead=false;
    this.rl=createInterface({input:this.proc.stdout});
    this.rl.on('line',line=>{
      this.lines.push(line);
      if(this.waiter&&this.waiter.test(line)){
        const w=this.waiter;this.waiter=null;clearTimeout(w.timer);w.resolve(line);
      }
    });
    this.proc.on('error',e=>this.fail(e));
    this.proc.on('exit',()=>this.fail(new Error('Engine exited')));
    this.proc.stderr.resume();
    this.proc.stdin.on('error',e=>this.fail(e));
  }
  fail(e){this.dead=true;if(this.waiter){const w=this.waiter;this.waiter=null;clearTimeout(w.timer);w.reject(e);}}
  send(line){if(this.dead)throw new Error('Engine unavailable');this.proc.stdin.write(line+'\n');}
  ask(line,test,ms=5000){
    if(this.waiter)throw new Error('Concurrent UCI requests');
    return new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>{this.waiter=null;this.proc.kill();reject(new Error('Engine timed out'));},ms);
      this.waiter={test,resolve,reject,timer};
      try{this.send(line);}catch(e){this.waiter=null;clearTimeout(timer);reject(e);}
    });
  }
  async start(){await this.ask('uci',l=>l==='uciok');await this.ask('isready',l=>l==='readyok');}
  close(){if(!this.dead){try{this.send('quit');}catch{} const p=this.proc;setTimeout(()=>{if(p.exitCode===null)p.kill();},300).unref();}this.rl.close();}
}
export async function inspect(binary,moves,opts=null){
  if(!Array.isArray(moves)||moves.length>1000||moves.some(m=>!isMove(m)))throw new Error('Invalid move list');
  const started=performance.now();
  const u=new UCI(binary);
  try{
    await u.start();
    const style=getStyle(opts?.style??'balanced');
    if(!style)throw new Error('Unsupported strategic preference');
    if(style.id!=='balanced'){
      if(!u.lines.some(l=>l.startsWith('option name Style type combo')))throw new Error('Engine does not support requested style');
      u.send('setoption name Style value '+style.uci);
      await u.ask('isready',l=>l==='readyok');
    }
    u.send('position startpos'+(moves.length?' moves '+moves.join(' '):''));
    const fen=(await u.ask('fen',x=>x.startsWith('info string fen '))).slice(16);
    const statusLine=await u.ask('status',x=>x.startsWith('info string status '));
    const status=Object.fromEntries([...statusLine.matchAll(/(side|check|halfmove|insufficient|legal) ([^\s]+)/g)].map(m=>[m[1],m[2]]));
    const legal=(await u.ask('legalmoves',x=>x.startsWith('info string legalmoves'))).slice('info string legalmoves'.length).trim().split(/\s+/).filter(Boolean);
    const engineId=u.lines.find(line=>line.startsWith('id name '))?.slice(8)??'Unknown UCI engine';
    const result={engineId,fen,side:status.side,check:status.check==='1',halfmove:Number(status.halfmove),insufficient:status.insufficient==='1',legal};
    if(opts&&legal.length){
      const {increment,depth}=opts;
      const budgetClocks={white:opts.white,black:opts.black};
      const startupElapsedMs=Math.ceil(performance.now()-started);
      budgetClocks[status.side]=Math.max(1,budgetClocks[status.side]-startupElapsedMs-35);
      const {white,black}=budgetClocks;
      const t=performance.now();const mark=u.lines.length;
      const remaining=status.side==='white'?white:black;
      let command='go wtime '+Math.max(1,Math.floor(white))+' btime '+Math.max(1,Math.floor(black))+' winc '+increment+' binc '+increment;
      if(depth!==null)command+=' depth '+depth;
      const best=(await u.ask(command,x=>x.startsWith('bestmove '),Math.ceil(remaining)+5000)).split(/\s+/)[1];
      if(!legal.includes(best))throw new Error('Engine returned illegal move');
      const info=u.lines.slice(mark).filter(x=>x.startsWith('info depth ')).at(-1)||'';
      const n=k=>{const m=info.match(new RegExp('(?:^|\\s)'+k+' (-?\\d+)'));return m?Number(m[1]):null;};
      result.search={move:best,engineId,style:style.id,startupElapsedMs,clockSentMs:remaining,actualSearchResponseMs:performance.now()-t,depth:n('depth'),nodes:n('nodes'),scoreCp:n('score cp'),mateIn:n('score mate')};
    }
    return result;
  }finally{u.close();}
}
