#!/usr/bin/env python3
"""Train a bounded position-evaluation residual from independent chess scores.

Ratings, played moves, identities and timing are excluded from the model inputs.
Select the regularization strength on validation games only.
"""
import argparse,json,collections
from pathlib import Path
import numpy as np

def correction(X,w):return np.clip(X@w,-2.5,2.5)
def stats(X,y,w):
    err=(X[:,0]+correction(X,w)-y)*100
    return {"positions":len(y),"maeCp":round(float(np.mean(np.abs(err))),3),
            "rmseCp":round(float(np.sqrt(np.mean(err**2))),3),
            "medianAbsoluteErrorCp":round(float(np.median(np.abs(err))),3)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--labeled",type=Path,required=True)
    p.add_argument("--header",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    args=p.parse_args()
    labeled=json.loads(args.labeled.read_text())
    assert labeled["verifiedPositions"]==len(labeled["rows"])
    seen=set();game_splits={}; filtered=[];excluded=collections.Counter()
    for row in labeled["rows"]:
        key=" ".join(row["fen"].split()[:4])
        assert key not in seen,"Duplicate board position";seen.add(key)
        assert game_splits.setdefault(row["game"],row["split"])==row["split"],"Game split leak"
        score=row["referenceScore"]
        if score["kind"]!="cp":excluded["mate"]+=1;continue
        if abs(score["value"])>1000:excluded["outside1000Cp"]+=1;continue
        filtered.append(row)
    X=np.array([r["features"] for r in filtered],dtype=np.float64)
    y=np.array([r["referenceScore"]["value"]/100 for r in filtered],dtype=np.float64)
    assert X.shape[1]==12 and np.isfinite(X).all()
    splits={s:np.array([r["split"]==s for r in filtered]) for s in ("train","validation","test")}
    assert all(mask.sum()>=100 for mask in splits.values())
    train,valid=splits["train"],splits["validation"]
    scale=np.maximum(np.sqrt(np.mean(X[train]**2,axis=0)),.1)
    Z=X[train]/scale
    residual=y[train]-X[train,0]
    trials=[]
    # Fit only training labels; select regularization only on validation.
    for ridge in [1,3,10,30,100,300,1000]:
        w=np.linalg.solve(Z.T@Z+ridge*np.eye(X.shape[1]),Z.T@residual)/scale
        trials.append((stats(X[valid],y[valid],w)["maeCp"],ridge,w))
    best,ridge,w=min(trials,key=lambda x:x[0])
    baseline={s:stats(X[m],y[m],np.zeros(12)) for s,m in splits.items()}
    candidate={s:stats(X[m],y[m],w) for s,m in splits.items()}
    report={"method":"Bounded ±250 CP ridge residual against independent 50,000-node Stockfish position scores. Whole-game splits, exact board deduplication; only validation selects ridge; test evaluated once.",
            "labelMethod":labeled["method"],"referenceEngine":labeled["referenceEngine"],
            "nodesPerPosition":labeled["nodesPerPosition"],"totalVerifiedPositions":labeled["verifiedPositions"],
            "excludedPositions":dict(excluded),"uniqueGames":len(game_splits),
            "candidateWeights":w.tolist(),"selectedRidge":ridge,
            "featureNames":["baseEval","pawnDifference","knightDifference","bishopDifference","rookDifference","queenDifference","openingFundamentals","slidingMobility","baseTimesPhase","kingSafety","endgameKingActivity","tempo"],
            "validationTrials":[{"ridge":r,"maeCp":m} for m,r,_ in trials],
            "baseline":baseline,"candidate":candidate,
            "testMaeReductionPct":round(100*(baseline["test"]["maeCp"]-candidate["test"]["maeCp"])/baseline["test"]["maeCp"],2),
            "limits":"These labels approximate chess position quality, not player identity or move choice. Static held-out accuracy is not playing strength; the separate candidate must be tested in real games."}
    args.header.write_text("#pragma once\n#include <array>\nconstexpr std::array<double,12> POSITION_CORRECTION={"+",".join(f"{v:.14g}" for v in w)+"};\n")
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
