#!/usr/bin/env python3
"""Compare complete legal move sets and perft counts with independent Stockfish.

This is a position/rules test, not a played game or accelerated time control.
"""
import argparse,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read_json(path): return json.loads(path.read_text())
class UCI:
    def __init__(self,path,reference=False):
        self.p=subprocess.Popen([str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
        self.reference=reference;self.send('uci');self.until('uciok')
        if reference:
            self.send('setoption name Threads value 1')
            self.send('setoption name Hash value 16')
        self.send('isready');self.until('readyok')
    def send(self,s):self.p.stdin.write(s+'\n');self.p.stdin.flush()
    def until(self,prefix):
        for line in self.p.stdout:
            if line.startswith(prefix):return line.strip()
        raise RuntimeError('UCI process exited unexpectedly')
    def legal(self,position):
        self.send(position)
        if not self.reference:
            self.send('legalmoves');return set(self.until('info string legalmoves').split()[3:])
        self.send('go perft 1');moves=set()
        for line in self.p.stdout:
            if line.startswith('Nodes searched:'):return moves
            m=re.match(r'([a-h][1-8][a-h][1-8][qrbn]?):\s+1\s*$',line)
            if m:moves.add(m[1])
        raise RuntimeError('Reference engine exited unexpectedly')
    def perft(self,position,n):
        self.send(position)
        self.send(f'go perft {n}' if self.reference else f'perft {n}')
        line=self.until('Nodes searched:' if self.reference else 'info string perft depth')
        return int(line.split()[-1])
    def close(self):
        self.send('quit');self.p.wait(timeout=10)
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--stockfish',type=Path,required=True)
    a.add_argument('--engine',type=Path,default=ROOT/'build/sirco-cheap-steak')
    a.add_argument('--out',type=Path,default=ROOT/'data/legality-results.json')
    a.add_argument('--extra-match',type=Path,action='append',default=[],help='Additional completed match JSON file')
    args=a.parse_args()
    sf=UCI(args.stockfish.resolve(),True);engine=UCI(args.engine.resolve())
    data=[ROOT/'benchmarks/baseline/matches.json',ROOT/'benchmarks/calibration/depth-1.json',ROOT/'benchmarks/calibration/depth-3.json',ROOT/'benchmarks/pacing/matches.json']+[p.resolve() for p in args.extra_match]
    specials=[
      ('initial','position startpos',3),
      ('castling','position fen r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1',2),
      ('en passant','position fen 4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1',2),
      ('pinned en passant','position fen k3r3/8/8/3pP3/8/8/8/4K3 w - d6 0 1',2),
      ('promotion','position fen 4k3/P7/8/8/8/8/7p/4K3 w - - 0 1',2),
      ('capture promotion','position fen 1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1',2),
      ('in check','position fen 4k3/8/8/8/8/8/4r3/4K3 w - - 0 1',2),
      ('castling through attack','position fen r3k2r/8/8/8/8/8/5r2/R3K2R w KQkq - 0 1',2),
      ('checkmate','position fen 7k/6Q1/6K1/8/8/8/8/8 b - - 0 1',2),
      ('stalemate','position fen 7k/5Q2/6K1/8/8/8/8/8 b - - 0 1',2)]
    result={'method':'Complete legal-move set comparisons against unrestricted Stockfish perft 1 on recorded engine-game positions, including terminal positions. Special rule positions also compare perft counts. No match simulated or accelerated.','data':[],'specialCases':[],'mismatches':[]}
    try:
        for path in data:
            games=read_json(path)['games'];count=0
            for game in games:
                moves=game['moves']
                for i in range(len(moves)+1):
                    prefix='position startpos'+(' moves '+' '.join(moves[:i]) if i else '')
                    own,ref=engine.legal(prefix),sf.legal(prefix);count+=1
                    if own!=ref:
                        result['mismatches'].append({'file':str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path.name),'game':game['game'],'ply':i,'onlySirco':sorted(own-ref),'onlyStockfish':sorted(ref-own)})
            result['data'].append({'file':str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path.name),'games':len(games),'positions':count})
            print(path.name,count,'positions',flush=True)
        for label,position,depth in specials:
            own,ref=engine.legal(position),sf.legal(position)
            a,b=engine.perft(position,depth),sf.perft(position,depth)
            result['specialCases'].append({'case':label,'legalMoves':len(own),'referenceLegalMoves':len(ref),'perftDepth':depth,'sircoNodes':a,'referenceNodes':b,'passed':own==ref and a==b})
            if own!=ref or a!=b:result['mismatches'].append({'case':label,'onlySirco':sorted(own-ref),'onlyStockfish':sorted(ref-own),'sircoNodes':a,'referenceNodes':b})
    finally:
        engine.close();sf.close()
    result['totalRecordedPositions']=sum(x['positions'] for x in result['data'])
    result['passed']=not result['mismatches']
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'recordedPositions':result['totalRecordedPositions'],'specialCases':len(result['specialCases']),'mismatches':len(result['mismatches']),'passed':result['passed']}))
    if not result['passed']:raise SystemExit(1)
if __name__=='__main__':main()
