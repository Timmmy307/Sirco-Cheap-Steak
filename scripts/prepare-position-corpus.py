#!/usr/bin/env python3
"""Prepare chess positions from anonymized public rated game records.

Input: JSON arrays with sourceRow, gameHash, rated, whiteRating, blackRating,
and SAN moves. No player identity or timing data is used by the evaluator.
Whole-game splits and cross-split position deduplication prevent trivial leakage.
"""
import argparse
import collections
import json
import random
import re
import subprocess
from pathlib import Path

BINS = (1200, 1500, 1800, 2100, 4000)
LIMITS = (55, 60, 60, 60, 35)
SAN = re.compile(r"([KQRBN])?([a-h]?)([1-8]?)(x?)([a-h][1-8])(?:=([QRBN]))?")

class Engine:
    def __init__(self, binary):
        self.proc = subprocess.Popen([str(binary)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
        self.ask("uci","uciok")
        self.ask("isready","readyok")
    def send(self,line):
        self.proc.stdin.write(line+"\n")
        self.proc.stdin.flush()
    def ask(self,cmd,prefix):
        self.send(cmd)
        for line in self.proc.stdout:
            if line.startswith(prefix): return line.strip()
        raise RuntimeError("Engine exited")
    def board(self,prefix):
        self.send("position startpos"+(" moves "+" ".join(prefix) if prefix else ""))
        fen=self.ask("fen","info string fen ")[16:]
        legal=self.ask("legalmoves","info string legalmoves").split()[3:]
        return fen,legal
    def features(self):
        x=[float(v) for v in self.ask("features","info string features").split()[3:]]
        if len(x)!=12: raise ValueError("Unsupported position feature vector")
        return x
    def close(self):
        self.send("quit");self.proc.wait(timeout=10)

def squares(fen):
    board={}
    for rank,row in zip(range(8,0,-1),fen.split()[0].split("/")):
        file=0
        for token in row:
            if token.isdigit():file+=int(token)
            else:
                board["abcdefgh"[file]+str(rank)]=token;file+=1
    return board

def san_move(san,fen,legal):
    san=san.replace("0","O").rstrip("+#?!")
    side=fen.split()[1]
    if san in ("O-O","O-O-O"):
        target=("e1" if side=="w" else "e8")+("g" if san=="O-O" else "c")+("1" if side=="w" else "8")
        if target in legal: return target
        raise ValueError("Illegal castling")
    m=SAN.fullmatch(san)
    if not m: raise ValueError("Unsupported SAN token")
    piece,file,rank,capture,target,promo=m.groups()
    piece=(piece or "P")
    if side=="b":piece=piece.lower()
    board=squares(fen)
    moves=[]
    for u in legal:
        origin=u[:2]
        if u[2:4]!=target or board.get(origin)!=piece:continue
        if file and origin[0]!=file:continue
        if rank and origin[1]!=rank:continue
        if (u[4:].upper() or None)!=promo:continue
        is_capture=target in board or (piece.upper()=="P" and origin[0]!=target[0])
        if bool(capture)!=is_capture:continue
        moves.append(u)
    if len(moves)!=1: raise ValueError("SAN not uniquely legal")
    return moves[0]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--engine",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    rows={}
    for path in sorted(args.source.glob("source-*.json")):
        for r in json.loads(path.read_text()):
            rows.setdefault(r["gameHash"],r)
    groups=collections.defaultdict(list)
    for r in rows.values():
        if r["rated"] and len(r["moves"].split())>=24:
            average=(r["whiteRating"]+r["blackRating"])/2
            groups[next((b for b in BINS if average<b),BINS[-1])].append(r)
    rng=random.Random(307)
    engine=Engine(args.engine.resolve())
    positions=[]; game_rows=[]; seen=set(); failures=collections.Counter()
    try:
        for upper,limit in zip(BINS,LIMITS):
            pool=groups[upper];rng.shuffle(pool)
            accepted=0
            for game in pool:
                if accepted>=limit:break
                tokens=game["moves"].split()
                last=min(len(tokens)-2,96)
                targets={round(12+j*(last-12)/7) for j in range(8)}
                prefix=[];game_positions=[]
                try:
                    for i in range(max(targets)+1):
                        fen,legal=engine.board(prefix)
                        if i in targets and legal:
                            game_positions.append({"ply":i,"fen":fen,"features":engine.features(),"legalCount":len(legal)})
                        if i<max(targets):
                            prefix.append(san_move(tokens[i],fen,legal))
                except ValueError as exc:
                    failures[str(exc)]+=1;continue
                # Entire games assigned to exactly one split. Dedup board states globally.
                rank=accepted%5
                split="test" if rank==0 else "validation" if rank==1 else "train"
                kept=[]
                for pos in game_positions:
                    key=" ".join(pos["fen"].split()[:4])
                    if key in seen:continue
                    kept.append(pos);seen.add(key)
                if not kept:continue
                accepted+=1
                gid=len(game_rows)+1
                game_rows.append({"game":gid,"sourceRow":game["sourceRow"],"split":split,
                                  "whiteRating":game["whiteRating"],"blackRating":game["blackRating"],
                                  "positions":len(kept)})
                for pos in kept:positions.append({"game":gid,"split":split,**pos})
    finally:
        engine.close()
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"positions.json").write_text(json.dumps(positions,separators=(",",":"))+"\n")
    source={"source":"Chess Game Dataset (Lichess), datasnaek; CC0, mirrored public CSV",
            "sourceUrl":"https://www.kaggle.com/datasets/datasnaek/chess",
            "mirrorUrl":"https://github.com/Tanvib24/chess-outcome-prediction/blob/main/data/games.csv",
            "mirrorBlob":"21bbb99067886a2a6eec881b99f30621cc2706a4",
            "sampledSourceRanges":[[1,151],[2001,2200],[4001,4200],[6001,6200],[8001,8200],[10001,10200],[12001,12200],[14001,14200],[16001,16200],[18001,18200],[19801,20059]],
            "method":"Seed 307; sample distinct rated games across average-rating coverage; sample up to eight positions between ply 12 and 96; split whole games; deduplicate identical board states globally. Ratings describe coverage only, not model inputs.",
            "sourceUniqueGames":len(rows),"acceptedGames":len(game_rows),"positions":len(positions),
            "parseFailures":dict(failures),"games":game_rows,
            "limits":"Public online game records; titles and human status are not independently verified; not a representative database sample."}
    (args.out/"corpus.json").write_text(json.dumps(source,indent=2)+"\n")
    print(json.dumps({**{k:v for k,v in source.items() if k not in ("games","sampledSourceRanges")},
          "splits":dict(collections.Counter(x["split"] for x in game_rows)),
          "positionSplits":dict(collections.Counter(x["split"] for x in positions))},indent=2))
if __name__=="__main__":main()
