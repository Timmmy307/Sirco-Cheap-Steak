#!/usr/bin/env python3
"""Verify independent game reviews and render the nominal reference calibration."""
import argparse,importlib.util,json,statistics
from pathlib import Path
def read(p):return json.loads(p.read_text())
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--reviews",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    batch=read(args.data/"matches.json");summary=batch["summary"]
    rules=read(args.data/"legality-results.json")
    assert rules["passed"]
    spec=importlib.util.spec_from_file_location("analyze",Path(__file__).with_name("analyze-moves.py"))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    reviews=[];method=None
    for g in batch["games"]:
        key=f"{g['variant']}-{g['referenceTarget']}-{g['studyColor']}"
        raw=read(args.reviews/(key+".json"))
        assert raw["independentLegalityCheck"]["verifiedPlies"]==g["plies"] and len(raw["games"])==1
        r=raw["games"][0]
        assert [x["move"] for x in r["moves"]]==g["moves"]
        assert [x["engine"] for x in r["moves"]]==[x["engine"] for x in g["moveData"]]
        method=method or raw["method"]
        assert method==raw["method"]
        reviews.append({**r,"game":g["game"],"variant":g["variant"],"referenceTarget":g["referenceTarget"]})
    rows=[r for g in reviews for r in g["moves"]]
    assert len(rows)==summary["verifiedClockPlies"]
    analysis={"method":method,"verifiedPlies":len(rows),"games":reviews}
    for v in ("candidate","baseline"):
        group=[r for g in reviews if g["variant"]==v for r in g["moves"]]
        analysis[v]={k:mod.metrics([r for r in group if r["engine"]==k]) for k in ("study","stockfish")}
    (args.data/"analysis.json").write_text(json.dumps(analysis,indent=2)+"\n")
    lines=["# Position-evaluation candidate — real-clock reference calibration","",
           "Completed unrated local matches under actual 5+0 clocks, using the same explicitly selected three-second presentation target, unrestricted search and balanced strategy. The experimental candidate and original baseline were tested against independently configured Stockfish. Neither game clocks nor time-control durations were accelerated.","",
           f"**Reference:** {summary['referenceEngine']}. **Completed matches:** {summary['completedGames']}; **verified move clock records:** {len(rows)}.",
           f"**Full rule comparisons:** {rules['totalRecordedPositions']} archived positions and {len(rules['specialCases'])} special rule cases; {len(rules['mismatches'])} mismatches.",
           ""]
    if summary["replacementCompletedGames"]:
        lines += [f"The initial run completed {summary['initialCompletedGames']} matches before an environment restart interrupted the other {summary['replacementCompletedGames']}. Interrupted games are excluded. The missing fixtures were replayed from the standard starting position with fresh full clocks. The original run had twelve concurrent games; the replacement run had six. Host contention and this restart limit comparability; no partial game was counted.",""]
    lines += ["## Results by reference target","",
              "| Engine | Stockfish nominal target | W-D-L |",
              "|---|---:|---:|"]
    for v in summary["variants"]:
        for r in v["perTarget"]:
            lines.append(f"| {v['variant']} | {r['target']} | {r['wins']}-{r['draws']}-{r['losses']} |")
    lines+=["","## Provisional reference fit","",
            "| Engine | Games | W-D-L | Nominal fit | Approx. 95% likelihood interval |",
            "|---|---:|---:|---:|---|"]
    for v in summary["variants"]:
        lo,hi=v["approx95LikelihoodInterval"]
        interval=f"{lo if lo is not None else 'open'}–{hi if hi is not None else 'open'}"
        fit=v["nominalRatingFit"] if v["nominalRatingFit"] is not None else "unbounded"
        lines.append(f"| {v['variant']} | {v['games']} | {v['wins']}-{v['draws']}-{v['losses']} | {fit} | {interval} |")
    lines += ["","The fit uses a logistic expected-score model against the nominal reference settings. It is not a verified Lichess, Chess.com or FIDE rating. Intervals are approximate and the limited reference games may not be independent.",
              "", "## Matched reference settings (2200 and 2600)", "",
              "| Engine | Games | Score | W-D-L |","|---|---:|---:|---:|"]
    for v in summary["matchedResults"]:
        lines.append(f"| {v['variant']} | {v['games']} | {v['score']}/{v['games']} | {v['wins']}-{v['draws']}-{v['losses']} |")
    lines += ["","## Independent move-quality analysis","",
              "| Engine | AI moves | Mean CP loss | 200+ CP drops |",
              "|---|---:|---:|---:|"]
    for v in ("candidate","baseline"):
        m=analysis[v]["study"]
        lines.append(f"| {v} | {m['moves']} | {m['meanCpLoss']} | {m['loss200Plus']} |")
    lines += ["","## Actual engine workload on the matched reference targets","",
              "| Engine | Mean actual turn (s) | Mean completed search depth | Median reported nodes/second |",
              "|---|---:|---:|---:|"]
    for v in ("candidate","baseline"):
        turns=[r for g in batch["games"] if g["variant"]==v and g["referenceTarget"] in summary["matchedTargets"] for r in g["moveData"] if r["engine"]=="study"]
        searched=[r for r in turns if r.get("nodes") and r.get("depth") is not None and r.get("actualSearchResponseMs")]
        speed=statistics.median(1000*r["nodes"]/r["actualSearchResponseMs"] for r in searched)
        lines.append(f"| {v} | {statistics.mean(r['actualWallMs'] for r in turns)/1000:.3f} | {statistics.mean(r['depth'] for r in searched):.2f} | {speed:.0f} |")
    lines += ["","Actual turn time includes declared presentation waiting; reported nodes/second is approximate (last completed depth, measured response). Different positions and shared-host contention mean these figures do not isolate the cost of the new evaluator.",""]
    lines += ["",f"{method} Move-quality estimates are finite-search numerical changes; mate evaluations are handled separately and comparison across different opponents is descriptive.",
              "", "## Individual games","",
              "| Engine | Reference | Color | Result | Termination | Plies | Duration (s) | Batch |",
              "|---|---:|---|---|---|---:|---:|---|"]
    for g in batch["games"]:
        lines.append(f"| {g['variant']} | {g['referenceTarget']} | {g['studyColor']} | {g['result']} | {g['termination']} | {g['plies']} | {g['wallTimeMs']/1000:.1f} | {g['runBatch']} |")
    lines += ["","## Deployment decision","",
              "The baseline remains the default. The separately trained candidate's static evaluation results were mixed (online held-out MAE improved, but validation and World Championship MAE worsened). This small shared-host match series does not establish a stable population rating or a proven strength improvement. The service keeps the candidate's experimental identity and prevents inherited rated play.",
              "The training method and complete held-out position records are documented in [position learning](position-learning.md). The raw match and analysis records are in [benchmarks/position-calibration](../../benchmarks/position-calibration/)."]
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text("\n".join(lines)+"\n")
    print("\n".join(lines))
if __name__=="__main__":main()
