#!/usr/bin/env python3
"""Validate completed real-clock disclosed-AI rating-reference matches."""
import argparse
import json
import statistics
from pathlib import Path

RATINGS = [(1320, "cheap-steak-novice", 1), (1448, "cheap-steak-club", 3),
           (2200, "cheap-steak", None), (2600, "cheap-steak", None)]
def summarize(runs):
    profiles = []
    all_games = []
    reference = None
    for target, bot, cap in RATINGS:
        games = []
        for color in ("white", "black"):
            record = json.loads((runs / f"{target}-{color}.json").read_text())
            tc = record["timeControl"]
            assert record["referenceTarget"] == target
            assert record["botId"] == bot and record["style"] == "balanced"
            assert tc["baseMs"] == 300000 and tc["incrementMs"] == 0
            assert tc["studyDepthCap"] == cap and tc["paceMode"] == "3s"
            assert "no acceleration" in tc["clockMode"]
            assert tc["presentationPacing"]["disclosed"]
            assert len(record["games"]) == 1
            game = record["games"][0]
            assert game["studyColor"] == color
            assert game["result"] in ("0-1", "1-0", "1/2-1/2")
            assert game["termination"] != "safety-ply-cap"
            assert game["plies"] == len(game["moves"]) == len(game["moveData"])
            reference = reference or record["stockfish"]["id"]
            assert record["stockfish"]["id"] == reference
            clocks = {"white": 300000, "black": 300000}
            for i, (move, row) in enumerate(zip(game["moves"], game["moveData"]), 1):
                side = "white" if i % 2 else "black"
                assert row["ply"] == i and row["side"] == side
                assert row["engine"] == ("study" if side == color else "stockfish")
                assert row["move"] == move and row["clockBeforeMs"] == clocks
                assert row["actualWallMs"] >= 0
                clocks = clocks.copy()
                clocks[side] -= row["actualWallMs"]
                assert clocks == row["clockAfterMs"] and clocks[side] > 0
                if row["engine"] == "study":
                    assert row["style"] == "balanced"
                    assert row["presentationPacing"]["mode"] == "3s"
            assert all(0 <= game["finalClocksMs"][s] <= clocks[s] for s in clocks)
            if game["termination"] == "time-forfeit":
                assert 0 in game["finalClocksMs"].values()
            game = {**game, "game": len(all_games) + 1,
                    "referenceTarget": target, "botId": bot}
            all_games.append(game)
            games.append(game)
        rows = [r for g in games for r in g["moveData"]]
        own = [r for r in rows if r["engine"] == "study"]
        wins = sum(g["result"] == ("1-0" if g["studyColor"] == "white" else "0-1") for g in games)
        draws = sum(g["result"] == "1/2-1/2" for g in games)
        profiles.append({
            "referenceTarget": target, "botId": bot, "searchDepthCap": cap,
            "wins": wins, "draws": draws, "losses": len(games)-wins-draws,
            "verifiedClockPlies": len(rows),
            "meanActualAiTurnMs": round(statistics.mean(r["actualWallMs"] for r in own), 2) if own else None,
            "meanAiCalculationMs": round(statistics.mean(r["actualSearchResponseMs"] for r in own), 2) if own else None,
            "games": [{k: g[k] for k in ("game", "studyColor", "result", "termination", "plies",
                                        "wallTimeMs", "finalClocksMs")} for g in games]})
    summary = {
        "method": "Actual local 5+0 chess clocks, disclosed uniform 3-second presentation preference, two colors per nominal Stockfish reference. No clock acceleration.",
        "referenceEngine": reference, "profiles": profiles, "completedGames": len(all_games),
        "verifiedClockPlies": sum(p["verifiedClockPlies"] for p in profiles),
        "limitations": "Two games per setting; nominal engine settings are not human-pool ratings; no human-origin test or model."
    }
    return summary, all_games

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    summary, games = summarize(args.runs)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out/"summary.json").write_text(json.dumps(summary, indent=2)+"\n")
    (args.out/"matches.json").write_text(json.dumps({"summary": summary, "games": games}, indent=2)+"\n")
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
