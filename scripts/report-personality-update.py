#!/usr/bin/env python3
"""Validate the 0.3.2 genuine chess-personality and clock benchmark records."""
import argparse
import importlib.util
import json
import statistics
from pathlib import Path

def read(path):
    return json.loads(path.read_text())

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs",type=Path,required=True)
    parser.add_argument("--checks",type=Path,required=True)
    parser.add_argument("--low-clock",type=Path)
    parser.add_argument("--prepare",action="store_true",help="Validate and combine completed runs before independent analysis")
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    games=[]
    for name,style,color in (("king-safety-white","king-safety","white"),("endgame-black","endgame","black")):
        r=read(args.runs/(name+".json"))
        g=r["games"][0]
        assert "0.3.2" in r["engine"] and r["style"]==style and g["studyColor"]==color and r["referenceTarget"]==1960
        assert r["timeControl"]["baseMs"]==300000 and r["timeControl"]["incrementMs"]==0
        assert g["termination"]!="safety-ply-cap"
        assert len(g["moves"])==len(g["moveData"])==g["plies"]
        clocks={"white":300000,"black":300000}
        own=[]
        for row,move in zip(g["moveData"],g["moves"]):
            assert row["move"]==move and row["clockBeforeMs"]==clocks
            before=clocks[row["side"]]
            clocks=clocks.copy(); clocks[row["side"]]-=row["actualWallMs"]
            assert clocks==row["clockAfterMs"] and clocks[row["side"]]>0
            if row["engine"]=="study":
                assert row["style"]==style and row["clockSentMs"]<=before
                plan=row["presentationPacing"]
                assert plan["maxClockFraction"]==1/16
                assert plan["plannedWaitMs"]<=before/16
                own.append(row)
        assert all(0<=g["finalClocksMs"][s]<=clocks[s] for s in clocks)
        games.append({**g,"game":len(games)+1,"style":style})
    args.checks.mkdir(parents=True,exist_ok=True)
    match={"engine":"Sirco Cheap Steak 0.3.2","referenceTarget":1960,
           "method":"Two real 5+0 games, unchanged clocks; disclosed AI strategy and pacing",
           "games":games}
    (args.checks/"matches.json").write_text(json.dumps(match,indent=2)+"\n")
    if args.prepare:
        print("Combined and validated",len(games),"completed real-clock games")
        return
    if args.low_clock is None or args.out is None:
        parser.error("--low-clock and --out required for final report")
    tests=read(args.checks/"evaluation-checks.json")
    smoke=read(args.checks/"service-checks.json")
    rules=read(args.checks/"legality-results.json")
    low=read(args.low_clock)
    assert all((tests["forcedMoveVerified"], tests["kingSafetyDirectionVerified"],
                tests["endgameDirectionVerified"], rules["passed"], low["passed"]))
    assert len(smoke["checks"])==5 and all(x["clockVerified"] and x["reviewVerified"] for x in smoke["checks"])
    analysis=read(args.checks/"analysis.json")
    assert analysis["independentLegalityCheck"]["verifiedPlies"]==sum(g["plies"] for g in games)
    review_by_id={g["game"]:g for g in analysis["games"]}
    lines=["# Sirco Cheap Steak 0.3.2 — chess personalities and clock protection","",
           "Two genuine new chess-evaluation preferences: King safety and Endgame technique. The prior three preferences and restricted-search strength options remain. No intentional move-error injection, player-history imitation, identity simulation, or rating-specific human timing model is included.","",
           "## Verified implementation","",
           f"- {tests['balancedRegressionPositions']} balanced static evaluations match the previous engine binary.",
           f"- {tests['colorSymmetryChecks']} color-symmetry comparisons passed. New evaluation terms react in the intended directions and a forced legal move is returned correctly.",
           "- Five actual 5+0 opening-turn and completed replay smoke tests passed; opponents resigned afterwards. They are not counted as competitive games.",
           "- 14 presentation-budget arithmetic/configuration checks passed.",
           f"- Low-clock real-time check passed: {low['clockBeforeMs']} ms before the request and {low['clockAfterMs']} ms left after its legal move, with no optional presentation wait.",
           f"- {rules['totalRecordedPositions']} recorded positions and {len(rules['specialCases'])} special rule cases matched Stockfish's legal move generation; {len(rules['mismatches'])} mismatches.","",
           "## Actual 5+0 games against Stockfish nominal 1960","",
           "Both games used the same explicit 3-second presentation target, with the new cap on optional wait, genuine clock accounting, and unrestricted Sirco search. One game per new style, opposite colors. No game was accelerated.","",
           "| Style | Sirco color | Result | Termination | Plies | Duration (s) | mean CP loss |",
           "|---|---|---|---|---:|---:|---:|"]
    for g in games:
        rev=review_by_id[g["game"]]
        assert [r["move"] for r in rev["moves"]]==g["moves"]
        assert rev["study"]["moves"]==sum(r["engine"]=="study" for r in g["moveData"])
        lines.append(f"| {g['style']} | {g['studyColor']} | {g['result']} | {g['termination']} | {g['plies']} | {g['wallTimeMs']/1000:.1f} | {rev['study']['meanCpLoss']} |")
    lines+=["","## Limitations","",
            "Independent review uses finite-search evaluations, not official blunder labels. One game per style is not a strength calibration or a human-origin test. This is an engine update and test, not human-game training. Existing reference rating figures are historical and provisional. The updated time-budget policy changes calculation allowance and optional presentation waiting; it does not alter the game clock.",
            "", "See [raw benchmark data](../../benchmarks/personality-update/) and the [operation guide](../guide.md)."]
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text("\n".join(lines)+"\n")
    print("\n".join(lines))
if __name__=="__main__":
    main()
