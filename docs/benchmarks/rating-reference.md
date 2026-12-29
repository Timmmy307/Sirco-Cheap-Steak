# Real-clock rating reference benchmark

Eight actual local 5+0 games, one as White and one as Black for each nominal Stockfish target. Sirco 0.3.1 used its existing disclosed AI strength configurations and balanced strategy. The same explicit three-second minimum presentation setting was used everywhere, with real clock accounting and no clock acceleration. All games ran on a shared host, and completed games were independently evaluated. No user accounts or external chess sites were used.

**Reference build:** Stockfish dev-20261226-2ff5946d. **Completed:** 8 games. **Verified moves:** 740.
**Full legal-move comparisons:** 3647 archived positions and 10 special rule cases; 0 mismatches.

## Results

| Stockfish nominal target | Sirco search configuration | W-D-L | Mean actual turn | Mean calculation | Mean CP loss | 200+ CP drops |
|---:|---|---:|---:|---:|---:|---:|
| 1320 | Depth cap 1 | 0-0-2 | 3.001s | 0.002s | 82.0 | 9 |
| 1448 | Depth cap 3 | 1-0-1 | 3.001s | 0.028s | 49.6 | 5 |
| 2200 | Unrestricted | 2-0-0 | 4.527s | 3.993s | 40.1 | 7 |
| 2600 | Unrestricted | 1-0-1 | 4.851s | 4.289s | 25.5 | 2 |

## Individual games

| Reference | Sirco color | Result | Termination | Plies | Duration (s) |
|---:|---|---|---|---:|---:|
| 1320 | white | 0-1 | checkmate | 126 | 471.6 |
| 1320 | black | 1-0 | checkmate | 23 | 121.0 |
| 1448 | white | 1-0 | checkmate | 77 | 394.0 |
| 1448 | black | 1-0 | checkmate | 49 | 247.6 |
| 2200 | white | 1-0 | checkmate | 89 | 518.7 |
| 2200 | black | 0-1 | checkmate | 148 | 598.1 |
| 2600 | white | 0-1 | checkmate | 118 | 563.7 |
| 2600 | black | 0-1 | checkmate | 110 | 560.9 |

## Interpretation and limits

Across all games Sirco won 4, drew 0, and lost 4. Independent review identified 23 evaluation drops of at least 200 centipawns, of 325 comparable Sirco moves.
The restricted profiles' relatively short calculations are expected from shallow search; their visible turns include the same explicitly selected presentation wait. A short calculation is not evidence of a human-speed move. The higher-reference tests used the same engine with unrestricted search rather than a separately calibrated high-Elo timing policy.
Review: Unrestricted Stockfish, 100000 nodes/position, one thread. CP losses are nonnegative evaluation drops; mate evaluations counted separately. These are approximate evaluation changes, not platform blunder labels. Moves with mate scores are counted separately in the raw review.
Only two games were played at each setting. This does not establish a stable new Elo estimate; the higher target tests share the same unrestricted Sirco configuration. A nominal Stockfish rating is not a verified human rating. The binary's UCI rating range starts at 1320, so a 600-rated result is not available. No engine behavior or timing distribution was fitted to human games.

See [chess expertise research](chess-skill-research.md) for the literature review and [raw benchmark records](../../benchmarks/rating-reference/) for the move and clock logs.

To reproduce these tests, run:

    bash scripts/run-rating-reference.sh /path/to/stockfish data/new-rating-test

The summary only accepts complete real-clock match records. Individual postgame review can be reproduced with `scripts/analyze-moves.py` at 100,000 nodes per position. Then use `scripts/report-ratings.py` with the aggregate and review folders.
