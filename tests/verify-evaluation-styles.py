#!/usr/bin/env python3
"""Deterministic static chess-evaluation and forced-move checks (not simulated games)."""
import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STYLES = ("Balanced", "Activity", "Structure", "KingSafety", "Endgame")
POSITIONS = {
    "start": ("startpos", 0),
    "sheltered": ("fen r4rk1/ppp2ppp/2n5/3p4/3P4/2N2N2/PPP2PPP/R4RK1 w - - 0 1", 352),
    "exposed": ("fen r4rk1/ppp2ppp/2n5/3p4/3P2PP/2N2N2/PPP2P2/R4RK1 w - - 0 1", 388),
    "central_king": ("fen 8/8/4k3/8/3K4/3P4/8/8 w - - 0 1", 131),
    "edge_king": ("fen 8/8/4k3/8/K7/3P4/8/8 w - - 0 1", 107),
    "development": ("fen rnbqkbnr/pppppppp/8/8/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 0 2", -82)
}
# Expected balanced values were verified against the prior 0.3.1 executable.
def uci(binary, commands):
    result = subprocess.run([str(binary)], input="uci\n"+"\n".join(commands)+"\nquit\n",
                            capture_output=True, text=True, check=True, timeout=20)
    return result.stdout

def ev(binary, style, position):
    text = uci(binary, [f"setoption name Style value {style}", f"position {position}", "evaluate"])
    score = re.findall(r"info string evaluation cp (-?\d+)", text)
    if not score:
        raise RuntimeError("Engine did not return a static evaluation")
    return int(score[-1])

def mirrored(position):
    _, fen = position.split(" ", 1)
    board, side, rights, ep, half, full = fen.split()
    rights = rights.swapcase() if rights != "-" else "-"
    ep = ep[0]+str(9-int(ep[1])) if ep != "-" else "-"
    return "fen "+"/".join(r.swapcase() for r in board.split("/")[::-1])+" "+("b" if side=="w" else "w")+" "+rights+" "+ep+" "+half+" "+full

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine",type=Path,default=ROOT/"build/sirco-cheap-steak")
    parser.add_argument("--previous",type=Path,help="Optional previous 0.3.1 binary for direct regression check")
    parser.add_argument("--out",type=Path,default=ROOT/"data/test-results/evaluation-styles.json")
    args=parser.parse_args()
    engine=args.engine.resolve()
    rows={}
    symmetries=0
    for name,(position,prior) in POSITIONS.items():
        values={style:ev(engine,style,position) for style in STYLES}
        assert values["Balanced"]==prior,(name, values)
        if args.previous:
            assert ev(args.previous.resolve(),"Balanced",position)==prior
        if position.startswith("fen "):
            for style in STYLES:
                assert values[style]==ev(engine,style,mirrored(position)),(name,style,"symmetry")
                symmetries+=1
        rows[name]={"position":position,"previousBalancedCp":prior,"evaluationsCp":values}
    extra=lambda name,style: rows[name]["evaluationsCp"][style]-rows[name]["evaluationsCp"]["Balanced"]
    assert extra("sheltered","KingSafety")>extra("exposed","KingSafety")
    assert extra("central_king","Endgame")>extra("edge_king","Endgame")
    assert extra("central_king","KingSafety")==0
    assert extra("exposed","Endgame")==0
    assert all(v==0 for v in rows["start"]["evaluationsCp"].values())
    forced="fen k7/8/2K5/8/8/8/8/R7 b - - 0 1"
    legal=re.search(r"info string legalmoves(.*)",uci(engine,[f"position {forced}","legalmoves"]))
    assert legal and legal.group(1).split()==["a8b8"]
    with subprocess.Popen([str(engine)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
        proc.stdin.write(f"uci\nposition {forced}\ngo wtime 300000 btime 300000 winc 0 binc 0\n")
        proc.stdin.flush()
        for line in proc.stdout:
            if line.startswith("bestmove "):
                assert line.strip()=="bestmove a8b8",line
                break
        else:
            raise AssertionError("Missing forced bestmove")
        proc.stdin.write("quit\n");proc.stdin.flush()
        assert proc.wait(timeout=10)==0
    result={"method":"Static evaluations and a forced legal move, not chess match simulation",
            "balancedRegressionPositions":len(rows),"directPreviousBinaryCheck":bool(args.previous),
            "colorSymmetryChecks":symmetries,"forcedLegalMove":"a8b8","forcedMoveVerified":True,
            "kingSafetyDirectionVerified":True,"endgameDirectionVerified":True,"positions":rows}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="positions"}))
if __name__=="__main__":main()
