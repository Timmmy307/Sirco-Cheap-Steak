#!/usr/bin/env python3
"""Join independent postgame reviews and render a reproducible rating-reference report."""
import argparse
import importlib.util
import json
from pathlib import Path

def load_metrics():
    spec = importlib.util.spec_from_file_location("analyze_moves", Path(__file__).with_name("analyze-moves.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.metrics

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Aggregate summary and matches")
    parser.add_argument("--reviews", type=Path, required=True, help="Individual independent game reviews")
    parser.add_argument("--out", type=Path, required=True, help="Markdown output")
    args = parser.parse_args()
    match = json.loads((args.data / "matches.json").read_text())
    summary = match["summary"]
    legality = json.loads((args.data / "legality-results.json").read_text())
    assert legality["passed"], "Rule validation failed"
    reviews = []
    method = None
    for game in match["games"]:
        path = args.reviews / f"{game['referenceTarget']}-{game['studyColor']}.json"
        independent = json.loads(path.read_text())
        assert independent["independentLegalityCheck"]["verifiedPlies"] == game["plies"]
        assert len(independent["games"]) == 1
        review = independent["games"][0]
        assert [r["move"] for r in review["moves"]] == game["moves"]
        assert [r["engine"] for r in review["moves"]] == [r["engine"] for r in game["moveData"]]
        method = method or independent["method"]
        assert independent["method"] == method
        reviews.append({**review, "game": game["game"], "referenceTarget": game["referenceTarget"]})
    metrics = load_metrics()
    all_rows = [r for g in reviews for r in g["moves"]]
    assert len(all_rows) == summary["verifiedClockPlies"]
    analysis = {"method": method,
                "independentLegalityCheck": {"verifiedPlies": len(all_rows), "method": "Stockfish perft 1 before all moves"},
                "limitations": "Finite-search evaluation estimates; not a human-origin assessment.",
                "games": reviews,
                **{who: metrics([r for r in all_rows if r["engine"] == who]) for who in ("study", "stockfish")}}
    (args.data / "analysis.json").write_text(json.dumps(analysis, indent=2) + "\n")
    lines = ["# Real-clock rating reference benchmark", "",
             "Eight actual local 5+0 games, one as White and one as Black for each nominal Stockfish target. Sirco 0.3.1 used its existing disclosed AI strength configurations and balanced strategy. The same explicit three-second minimum presentation setting was used everywhere, with real clock accounting and no clock acceleration. All games ran on a shared host, and completed games were independently evaluated. No user accounts or external chess sites were used.", "",
             f"**Reference build:** {summary['referenceEngine']}. **Completed:** {summary['completedGames']} games. **Verified moves:** {len(all_rows)}.",
             f"**Full legal-move comparisons:** {legality['totalRecordedPositions']} archived positions and {len(legality['specialCases'])} special rule cases; {len(legality['mismatches'])} mismatches.",
             "", "## Results", "",
             "| Stockfish nominal target | Sirco search configuration | W-D-L | Mean actual turn | Mean calculation | Mean CP loss | 200+ CP drops |",
             "|---:|---|---:|---:|---:|---:|---:|"]
    for p in summary["profiles"]:
        rows = [r for g in reviews if g["referenceTarget"] == p["referenceTarget"] for r in g["moves"] if r["engine"] == "study"]
        m = metrics(rows)
        cap = p["searchDepthCap"]
        cp = m["meanCpLoss"]
        lines.append(f"| {p['referenceTarget']} | {'Depth cap '+str(cap) if cap else 'Unrestricted'} | {p['wins']}-{p['draws']}-{p['losses']} | {p['meanActualAiTurnMs']/1000:.3f}s | {p['meanAiCalculationMs']/1000:.3f}s | {cp if cp is not None else 'N/A'} | {m['loss200Plus']} |")
    lines += ["", "## Individual games", "",
              "| Reference | Sirco color | Result | Termination | Plies | Duration (s) |",
              "|---:|---|---|---|---:|---:|"]
    for p in summary["profiles"]:
        for g in p["games"]:
            lines.append(f"| {p['referenceTarget']} | {g['studyColor']} | {g['result']} | {g['termination']} | {g['plies']} | {g['wallTimeMs']/1000:.1f} |")
    lines += ["", "## Interpretation and limits", "",
              f"Across all games Sirco won {sum(p['wins'] for p in summary['profiles'])}, drew {sum(p['draws'] for p in summary['profiles'])}, and lost {sum(p['losses'] for p in summary['profiles'])}. Independent review identified {analysis['study']['loss200Plus']} evaluation drops of at least 200 centipawns, of {analysis['study']['cpComparableMoves']} comparable Sirco moves.",
              "The restricted profiles' relatively short calculations are expected from shallow search; their visible turns include the same explicitly selected presentation wait. A short calculation is not evidence of a human-speed move. The higher-reference tests used the same engine with unrestricted search rather than a separately calibrated high-Elo timing policy.",
              f"Review: {method} These are approximate evaluation changes, not platform blunder labels. Moves with mate scores are counted separately in the raw review.",
              "Only two games were played at each setting. This does not establish a stable new Elo estimate; the higher target tests share the same unrestricted Sirco configuration. A nominal Stockfish rating is not a verified human rating. The binary's UCI rating range starts at 1320, so a 600-rated result is not available. No engine behavior or timing distribution was fitted to human games.",
              "", "See [chess expertise research](chess-skill-research.md) for the literature review and [raw benchmark records](../../benchmarks/rating-reference/) for the move and clock logs.",
              "", "To reproduce these tests, run:", "",
              "    bash scripts/run-rating-reference.sh /path/to/stockfish data/new-rating-test", "",
              "The summary only accepts complete real-clock match records. Individual postgame review can be reproduced with `scripts/analyze-moves.py` at 100,000 nodes per position. Then use `scripts/report-ratings.py` with the aggregate and review folders."]
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text("\n".join(lines)+"\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main()
