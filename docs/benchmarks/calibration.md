# Sirco Cheap Steak — real-clock calibration and evaluation learning

## New reference matches

Eight new games were completed with real 5+0 clocks, two games per color at each search setting, one thread per engine, starting from the ordinary chess initial position. Stockfish dev-20261226-2ff5946d was the reference engine. All eight finished by checkmate. The clock was neither accelerated nor replaced with a fixed per-move duration. Each player received its actual remaining clock via UCI; search response time was measured and subtracted from the active side. The two restricted-search opponents finish many calculations very quickly because their searches are shallow. They are **not human-timing models**.

| Sirco configuration | Stockfish nominal target | W-D-L | Score | Reference performance | Mean actual move response | Median response |
|---|---:|---:|---:|---:|---:|---:|
| Depth cap 1 | 1320 | 1-0-3 | 25% | 1129 | 0.0018 s | 0.0012 s |
| Depth cap 3 | 1448 | 2-0-2 | 50% | 1448 | 0.0144 s | 0.0082 s |
| Unrestricted v0.3 (previous 20 games) | 1448 | 19-0-1 | 95% | 1960 | 5.53 s | 5.81 s |

The reference performance calculation is target + 400 × log10(score/(1−score)). Four games per constrained setting cannot establish stable Elo. Different reference opponents also limit direct comparison. The normal unrestricted engine is stronger in the existing benchmark, but these figures are not equivalent to a human rating pool.

## All eight new games

| Search cap | Game | Sirco color | Result for Sirco | Plies | Actual game wall duration |
|---|---:|---|---|---:|---:|
| 1 | 1 | White | Loss | 62 | 199.300 s |
| 1 | 2 | Black | Loss | 39 | 145.309 s |
| 1 | 3 | White | Win | 49 | 221.153 s |
| 1 | 4 | Black | Loss | 59 | 181.062 s |
| 3 | 1 | White | Win | 85 | 251.148 s |
| 3 | 2 | Black | Win | 54 | 240.693 s |
| 3 | 3 | White | Loss | 46 | 140.173 s |
| 3 | 4 | Black | Loss | 79 | 228.984 s |

## Independent analysis

Unrestricted Stockfish reviewed every new position with 50,000 nodes per position and validated each of the **473 recorded plies** via legal-move generation. The review uses approximate numerical CP drops, not official chess-platform classifications. Forced mate scores are counted separately.

| Metric | Sirco cap 1 | SF 1320 | Sirco cap 3 | SF 1448 |
|---|---:|---:|---:|---:|
| All moves | 104 | 105 | 132 | 132 |
| CP comparable moves | 89 | 90 | 110 | 110 |
| Mean CP loss | 123.5 | 122.1 | 58.0 | 65.4 |
| Median CP loss | 34.0 | 35.0 | 12.5 | 8.5 |
| 50+ CP drop | 39 | 38 | 28 | 33 |
| 100+ CP drop | 28 | 24 | 19 | 20 |
| 200+ CP drop | 13 | 12 | 9 | 11 |
| Opponent mate signal entered | 7 | 1 | 2 | 2 |

The shallow configurations produce naturally occurring errors; the stronger search configuration made fewer large evaluation drops in these games. Results are not evidence of human likeness. The earlier unrestricted baseline used 100,000 nodes per position rather than 50,000; comparisons of move quality are approximate.

## Candidate learning

A separate candidate (v0.4) fitted ten static evaluation features from the previously completed real-clock game labels. Correction is bounded to ±300 CP. Entire games were separated into training, validation and test subsets; positions with mate scores or outside ±1000 CP were excluded.

| Split | Positions | Original MAE | Candidate MAE | Original RMSE | Candidate RMSE |
|---|---:|---:|---:|---:|---:|
| Training (10 games) | 503 | 204.74 | 164.75 | 293.22 | 230.14 |
| Validation (5 games) | 235 | 154.43 | 148.02 | 210.77 | 218.18 |
| Test (5 games) | 254 | 147.06 | 144.16 | 200.69 | 186.75 |

Held-out MAE improved 1.97%, RMSE improved 6.94%; validation RMSE worsened. These mixed static-evaluation results do not prove playing-strength improvement. The original C++ engine is retained as the service default; candidate requires an independent real-clock match before promotion.

## Software verification

The baseline and candidate both compiled with an optimized C++17 build and warnings enabled. Node service syntax checked. The loopback demo accepted an explicitly acknowledged 5+0 AI match, rejected a missing acknowledgment, validated legal moves, returned e7e5 after the human-side e2e4 move (10 actual seconds with the unrestricted engine), and persisted a completed match with a result after resignation. The integration contract is local only. It has not been tested with the partner's real API because that API has not been supplied.

## Reproduction

Build with `make`; use the official compatible Stockfish binary separately. For example:

    node scripts/calibrate-clock.mjs --stockfish /path/to/stockfish --study-depth 1 --elo 1320 --base-minutes 5 --games 4 --out data/calibration-depth-1.json
    python3 scripts/analyze-moves.py --stockfish /path/to/stockfish --match data/calibration-depth-1.json --nodes 50000 --out data/calibration-depth-1-analysis.json

The actual runs used independent single-game processes in parallel, alternating colors. The original per-game records are included in benchmarks/calibration/runs/. The aggregated JSON and independent analysis JSON preserve all move, clock, and evaluation data. Real matches may take several minutes per board. 
