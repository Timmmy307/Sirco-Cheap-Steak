#!/usr/bin/env python3
"""Summarize completed real-clock reference games and provisional rating fits."""
import argparse
import json
import math
from pathlib import Path

TARGETS={"candidate":[1960,2200,2400,2600],"baseline":[2200,2600]}
def rating_fit(games):
    # Nominal reference Elo is a benchmark covariate, not a verified population rating.
    # A draw contributes 0.5 to the descriptive likelihood; intervals are approximate.
    def ll(r):
        total=0
        for g in games:
            expected=1/(1+10**((g["referenceTarget"]-r)/400))
            score=g["score"]
            total+=score*math.log(max(expected,1e-30))+(1-score)*math.log(max(1-expected,1e-30))
        return total
    grid=range(-1500,6501)
    vals=[ll(r) for r in grid]
    i=max(range(len(vals)),key=vals.__getitem__)
    best=vals[i]
    interval=[r for r,v in zip(grid,vals) if v>=best-1.920729]
    return {"nominalRatingFit":grid[i] if i not in (0,len(vals)-1) else None,
            "approx95LikelihoodInterval":[interval[0] if interval[0]!=grid[0] else None,interval[-1] if interval[-1]!=grid[-1] else None],
            "method":"Logistic expected score versus nominal reference targets; draws as half a result; approximate profile likelihood interval. Tiny shared-host sample, not a human-pool or FIDE rating."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--replayed",nargs="*",default=[],help="Completed result filenames (without .json) replayed after an interrupted run")
    args=p.parse_args()
    allgames=[];batches=[];ref=None
    expected_names={f"{kind}-{rating}-{color}" for kind,ratings in TARGETS.items() for rating in ratings for color in ("white","black")}
    assert set(args.replayed)<=expected_names
    for variant,targets in TARGETS.items():
        subset=[]
        for target in targets:
            for color in ("white","black"):
                path=args.runs/f"{variant}-{target}-{color}.json"
                r=json.loads(path.read_text())
                expected="0.3.3 position-evaluation candidate" if variant=="candidate" else "0.3.2"
                assert expected in r["engine"] and r["referenceTarget"]==target and r["style"]=="balanced"
                tc=r["timeControl"]
                assert tc["baseMs"]==300000 and tc["incrementMs"]==0 and tc["paceMode"]=="3s" and tc["studyDepthCap"] is None
                assert "no acceleration" in tc["clockMode"]
                ref=ref or r["stockfish"]["id"]
                assert r["stockfish"]["id"]==ref
                assert len(r["games"])==1
                g=r["games"][0]
                assert g["studyColor"]==color and g["termination"]!="safety-ply-cap"
                assert g["result"] in ("1-0","0-1","1/2-1/2")
                assert len(g["moves"])==len(g["moveData"])==g["plies"]
                clock={"white":300000,"black":300000}
                for i,(row,move) in enumerate(zip(g["moveData"],g["moves"]),1):
                    side="white" if i%2 else "black"
                    assert row["ply"]==i and row["side"]==side and row["move"]==move and row["clockBeforeMs"]==clock
                    assert row["engine"]==("study" if side==color else "stockfish")
                    clock=clock.copy();clock[side]-=row["actualWallMs"]
                    assert clock==row["clockAfterMs"] and clock[side]>0
                    if row["engine"]=="study":
                        assert expected in row["engineId"] and row["style"]=="balanced"
                        assert row["presentationPacing"]["mode"]=="3s"
                assert all(0<=g["finalClocksMs"][s]<=clock[s] for s in clock)
                score=0.5 if g["result"]=="1/2-1/2" else int(g["result"]==("1-0" if color=="white" else "0-1"))
                g={**g,"game":len(allgames)+1,"variant":variant,"referenceTarget":target,"score":score,"runBatch":"replacement" if path.stem in args.replayed else "initial"}
                allgames.append(g);subset.append(g)
        by_target=[]
        for target in targets:
            games=[g for g in subset if g["referenceTarget"]==target]
            by_target.append({"target":target,"wins":sum(g["score"]==1 for g in games),
                              "draws":sum(g["score"]==0.5 for g in games),"losses":sum(g["score"]==0 for g in games)})
        batches.append({"variant":variant,"games":len(subset),"wins":sum(g["score"]==1 for g in subset),
                        "draws":sum(g["score"]==0.5 for g in subset),"losses":sum(g["score"]==0 for g in subset),
                        "totalPlies":sum(g["plies"] for g in subset),"perTarget":by_target,
                        **rating_fit(subset)})
    common=[]
    for variant in TARGETS:
        games=[g for g in allgames if g["variant"]==variant and g["referenceTarget"] in TARGETS["baseline"]]
        common.append({"variant":variant,"games":len(games),"score":sum(g["score"] for g in games),
                       "wins":sum(g["score"]==1 for g in games),"draws":sum(g["score"]==0.5 for g in games),"losses":sum(g["score"]==0 for g in games)})
    summary={"method":"Actual 5+0 service clocks, both colors per nominal target, same explicit three-second presentation setting and unlimited baseline/candidate search. No accelerated matches; shared CPU host.",
             "referenceEngine":ref,"completedGames":len(allgames),"verifiedClockPlies":sum(g["plies"] for g in allgames),
             "variants":batches,"matchedTargets":[2200,2600],"matchedResults":common,
             "replayedGames":args.replayed,"initialCompletedGames":len(allgames)-len(args.replayed),
             "replacementCompletedGames":len(args.replayed),
             "limitations":"Small benchmark and nominal reference engine settings only. Do not promote or advertise a human-pool rating from this alone."}
    args.out.mkdir(parents=True,exist_ok=True)
    for name,data in (("summary.json",summary),("matches.json",{"summary":summary,"games":allgames})):
        (args.out/name).write_text(json.dumps(data,indent=2)+"\n")
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
