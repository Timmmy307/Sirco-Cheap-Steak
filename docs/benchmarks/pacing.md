# Sirco Cheap Steak — disclosed AI pacing, actual 5+0 testing

## What changed

The local bot service offers explicitly labeled fixed 3-second and 6-second minimum AI turns (or off). The C++ engine is unchanged; existing Elo estimates relate to the unpaced baseline. Presentation pacing runs only in the local, disclosed AI service, counts against the real AI clock, and is omitted when calculation already reaches the minimum or the real clock is too low. It is not a human-behavior or account-impersonation model.

## Complete real-clock reference matches

5 complete 5+0 matches through the local HTTP API, with actual 300,000 ms on each side and no increments, no accelerated time. The lower-strength profiles played two games each, one per color; the unrestricted profile played one exploratory game against Stockfish set to nominal 1960. Each match is unrated to avoid mixing paced and unpaced Elo estimates. All 363 recorded moves passed exact per-move clock accounting and independent Stockfish legal-move verification. The game result is not a human-pool rating.

| Search cap | SF nominal target | W-D-L | AI turns | Mean turn (s) | Median turn (s) | Min–max turn (s) | Mean calculation (ms) | Mean presentation wait (s) |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | 1320 | 1-0-1 | 75 | 3.001 | 3.001 | 2.999–3.004 | 1.17 | 2.948 |
| 3 | 1448 | 1-0-1 | 73 | 3.001 | 3.001 | 2.999–3.003 | 11.38 | 2.947 |
| Unrestricted | 1960 | 1-0-0 | 34 | 6.019 | 5.756 | 3.000–10.054 | 5623.89 | 0.341 |

| Search cap | Sirco color | Result | Termination | Plies | Actual duration (s) |
|---|---|---|---|---:|---:|
| 1 | black | 1-0 | checkmate | 73 | 329.171 |
| 1 | white | 1-0 | checkmate | 77 | 351.930 |
| 3 | black | 1-0 | checkmate | 69 | 301.673 |
| 3 | white | 1-0 | checkmate | 77 | 351.189 |
| Unrestricted | white | 1-0 | checkmate | 67 | 465.785 |

The full-strength test is only one game, and the two restricted profiles only two games each. Four restricted games ran in parallel; the unrestricted match and clock check overlapped, so computational timing can depend on CPU load. The results are not a new Elo calibration. Earlier unpaced matches gave mean engine response times of 1.8 ms (depth 1), 14.4 ms (depth 3), and 5.53 s (unrestricted); those values timed the search response rather than the whole local service turn. The new logs separate genuine calculation from fixed optional waiting.

## Independent move quality

Unrestricted Stockfish reviewed every recorded position at 50,000 nodes per position, using perft-1 legality checks before each move. CP drops are numerical finite-search measurements, not official mistake labels or evidence of human likeness.

| Configuration | AI CP-comparable moves | Mean CP loss | 50+ CP | 100+ CP | 200+ CP | SF CP-comparable moves | SF mean CP loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 67 | 54.6 | 21 | 11 | 4 | 67 | 55.6 |
| 3 | 60 | 98.2 | 23 | 14 | 5 | 60 | 97.9 |
| Unrestricted | 29 | 38.3 | 9 | 3 | 1 | 29 | 129.9 |

## Actual opening-turn smoke checks

These are single-move tests on separate real 5+0 boards, not completed-game benchmarks. All three used the same depth-1 opening choice.

| Presentation option | Actual AI turn (s) | Search response (ms) | Actual wait (s) |
|---|---:|---:|---:|
| off | 0.129 | 0.518 | 0.000 |
| 3s | 3.003 | 1.921 | 2.974 |
| 6s | 6.002 | 0.643 | 5.893 |

The API rejected missing AI acknowledgment, invalid pacing, and attempts to combine pacing with the existing unpaced reference-rating updates. The in-progress presentation phase was visible during both paced tests.

## Severe clock-pressure verification

A separate unrestricted bot game used a real 5+0 clock. The test deliberately waited for the actual clock to reach approximately 2.2 seconds, then requested one legal bot move while the 6-second presentation preference was selected. This is a deadline safety check, not a match result or a model of a player.

- Clock available before move request: **2193 ms**
- Actual search response: **74.58 ms**
- Presentation wait: **0 ms**
- Clock remaining after move: **2035 ms**
- Move: g1f3
- Result: legal move returned before flag; presentation wait skipped. Independent Stockfish legal-move generation also verified this move.

A stalled client or CPU can still flag; the test does not guarantee survival under all schedules.

## Build and verification

The baseline and candidate both built from a clean source directory with C++17 and warning flags. All Node modules passed syntax checks. Eleven configuration and clock-reserve arithmetic checks passed; the completed opening-turn smoke checks were repeated against the final code.

## Research and limitations

A 2025 Cognitive Science study analyzed over 12 million online chess games and found an association between time spent thinking and the value of further calculation. A 2016 study of 100 speed-chess games similarly examined the importance of calculation. These are aggregate published findings, not raw human-game data analyzed by this project. See docs/research.md for references. The implementation uses actual chess clocks and fixed, disclosed presentation choices, not human timing imitation.

No external partner API was provided or integrated. The service remains local-only, standard chess, and requires explicit AI opponent acknowledgment.

## Data

- benchmarks/pacing/runs/: four individual raw lower-strength match records.
- benchmarks/pacing/high-strength/: one unrestricted reference match and one clock-pressure check.
- benchmarks/pacing/matches.json: full aggregated moves and timing records.
- benchmarks/pacing/timing-summary.json: per-profile timing and clock validation.
- benchmarks/pacing/analysis.json: independent legality and move quality evidence.
- benchmarks/pacing/verification/smoke-results.json: actual opening-turn results.
- benchmarks/baseline/matches.json and benchmarks/baseline/analysis.json: previous 20-game evidence.
