#!/usr/bin/env python3
"""Independently label archived positions and verify complete legal move sets.
This is post-position analysis, not a game or a human-move prediction task.
"""
import argparse
import concurrent.futures as cf
import json
import re
import subprocess
from pathlib import Path

class UCI:
    def __init__(self,path,stockfish):
        self.proc=subprocess.Popen([str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
        self.stockfish=stockfish
        self.send("uci")
        self.until("uciok")
        if stockfish:
            self.send("setoption name Threads value 1")
            self.send("setoption name Hash value 16")
            self.send("setoption name UCI_LimitStrength value false")
        self.send("isready");self.until("readyok")
    def send(self,line):
        self.proc.stdin.write(line+"\n");self.proc.stdin.flush()
    def until(self,marker):
        for line in self.proc.stdout:
            if line.startswith(marker):return line.strip()
        raise RuntimeError("UCI engine exited")
    def set_fen(self,fen): self.send("position fen "+fen)
    def legal(self):
        if not self.stockfish:
            self.send("legalmoves")
            return set(self.until("info string legalmoves").split()[3:])
        self.send("go perft 1")
        moves=set()
        for line in self.proc.stdout:
            if line.startswith("Nodes searched:"):return moves
            m=re.match(r"([a-h][1-8][a-h][1-8][qrbn]?):\s+1\s*$",line)
            if m:moves.add(m[1])
        raise RuntimeError("Missing perft output")
    def eval(self,nodes):
        self.send("go nodes "+str(nodes))
        score=None
        for line in self.proc.stdout:
            if line.startswith("info depth "):
                m=re.search(r"\bscore (cp|mate) (-?\d+)",line)
                if m:score={"kind":m[1],"value":int(m[2])}
            if line.startswith("bestmove "):
                if score is None:raise RuntimeError("Missing independent score")
                return score
        raise RuntimeError("Evaluator disconnected")
    def close(self):
        self.send("quit");self.proc.wait(timeout=15)

def worker(args):
    rows,reference,engine,nodes=args
    sf=UCI(reference,True);sirco=UCI(engine,False)
    out=[]
    try:
        for row in rows:
            sf.send("ucinewgame");sf.send("isready");sf.until("readyok")
            sf.set_fen(row["fen"]);sirco.set_fen(row["fen"])
            own,ref=sirco.legal(),sf.legal()
            if own!=ref or len(own)!=row["legalCount"]:
                raise RuntimeError(f"Independent legality mismatch, game {row['game']} position {row['ply']}")
            score=sf.eval(nodes)
            out.append({**row,"referenceScore":score})
    finally:
        sf.close();sirco.close()
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--positions",type=Path,required=True)
    p.add_argument("--stockfish",type=Path,required=True)
    p.add_argument("--engine",type=Path,required=True)
    p.add_argument("--nodes",type=int,default=50000)
    p.add_argument("--workers",type=int,default=7)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    if args.nodes<10000 or not 1<=args.workers<=16:p.error("Invalid node budget or worker count")
    rows=json.loads(args.positions.read_text())
    batches=[rows[i:i+35] for i in range(0,len(rows),35)]
    labeled=[]
    # Use independent UCI processes and clear reference hash before every position.
    with cf.ProcessPoolExecutor(args.workers) as pool:
        futures=[pool.submit(worker,(b,args.stockfish.resolve(),args.engine.resolve(),args.nodes)) for b in batches]
        for f in cf.as_completed(futures):
            labeled.extend(f.result())
            if len(labeled)%140==0 or len(labeled)==len(rows):
                print(f"Verified and labeled {len(labeled)}/{len(rows)} positions",flush=True)
    assert len(labeled)==len(rows)
    labeled.sort(key=lambda x:(x["game"],x["ply"]))
    # Obtain the actual reference build identity.
    ref=subprocess.run([str(args.stockfish.resolve())],input="uci\nquit\n",capture_output=True,text=True,check=True)
    engine_id=next(line[8:] for line in ref.stdout.splitlines() if line.startswith("id name "))
    result={"method":"Unrestricted Stockfish; fresh hash per position; exact full legal-move set compared independently; only position scores labeled.",
            "referenceEngine":engine_id,"nodesPerPosition":args.nodes,"verifiedPositions":len(labeled),"rows":labeled}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,separators=(",",":"))+"\n")
    print(f"Completed {len(labeled)} independent position evaluations",flush=True)
if __name__=="__main__":main()
