# Sirco Cheap Steak v0.3 — 20 real-clock blitz games

## Results

**19 wins, 1 loss, 0 draws** against Stockfish at a fixed nominal UCI Elo target of 1448. Score: **95%**. All twenty games ended in checkmate, and unrestricted Stockfish independently verified every one of the 1,323 recorded moves. White: 10/10 wins; Black: 9/10 wins.

Each board used an actual 5+0 chess clock (300,000 ms per side, no increment). All 20 games were completed; the overall run took approximately 22 minutes with up to eight boards in parallel. Average individual game duration: **7:06**.

The result implies a performance estimate near **1960** relative to the nominal 1448 reference, using the conventional logistic-score formula. This is provisional, not a verified human-pool or Chess.com Elo. A 95% score against a single weak opponent over 20 games is not sufficient to establish a stable rating; a stronger reference and larger series would be needed.

## Individual games

| Game | Sirco side | Result | Plies | Real duration | Sirco clock left | Stockfish clock left |
|---:|---|---|---:|---:|---:|---:|
| 1 | White | Win | 65 | 7:16 | 1:48 | 0:56 |
| 2 | Black | Win | 54 | 6:38 | 2:17 | 1:05 |
| 3 | White | Win | 37 | 5:39 | 2:43 | 1:39 |
| 4 | Black | Win | 74 | 7:48 | 1:31 | 0:42 |
| 5 | White | Win | 43 | 6:10 | 2:41 | 1:09 |
| 6 | Black | Win | 60 | 6:35 | 1:56 | 1:29 |
| 7 | White | Win | 75 | 8:00 | 1:34 | 0:27 |
| 8 | Black | Win | 58 | 6:54 | 2:13 | 0:53 |
| 9 | White | Win | 47 | 5:55 | 2:27 | 1:38 |
| 10 | Black | Loss | 165 | 9:28 | 0:25 | 0:07 |
| 11 | White | Win | 67 | 7:27 | 1:49 | 0:44 |
| 12 | Black | Win | 68 | 7:36 | 1:45 | 0:40 |
| 13 | White | Win | 65 | 7:21 | 1:48 | 0:51 |
| 14 | Black | Win | 74 | 7:33 | 1:41 | 0:46 |
| 15 | White | Win | 53 | 6:12 | 2:14 | 1:34 |
| 16 | Black | Win | 70 | 7:28 | 1:48 | 0:44 |
| 17 | White | Win | 53 | 6:24 | 2:16 | 1:21 |
| 18 | Black | Win | 70 | 7:00 | 1:48 | 1:12 |
| 19 | White | Win | 71 | 7:55 | 1:37 | 0:29 |
| 20 | Black | Win | 54 | 6:42 | 2:12 | 1:06 |

## Actual timing

| Metric | Cheap Steak | Stockfish |
|---|---:|---:|
| Moves | 666 | 657 |
| Mean actual calculation and response time (seconds) | 5.53 | 7.35 |
| Median actual calculation and response time (seconds) | 5.81 | 4.85 |

Both engines received their actual remaining white and black clocks through UCI. Wall-clock elapsed time was measured around each search response and subtracted from the active clock. Clock accounting was independently checked against every recorded move. The engine may finish calculation early when its search terminates. The test uses no artificial waiting, accelerated clock, or scripted human response times.

## Independent move quality assessment

Unrestricted Stockfish analyzed every completed position at **100,000 nodes per position** with one thread. A centipawn (CP) loss is a numerical evaluation drop from the mover’s perspective. Mate evaluations are handled separately; the thresholds are approximate numerical measurements, not official inaccuracy/mistake/blunder labels.

| Metric | Cheap Steak | Limited Stockfish |
|---|---:|---:|
| Recorded moves | 666 | 657 |
| CP-comparable moves | 565 | 558 |
| Mean CP loss | 27.6 | 74.3 |
| Median CP loss | 6.0 | 21.0 |
| 50+ CP drops | 85 | 185 |
| 100+ CP drops | 34 | 107 |
| 200+ CP drops | 13 | 47 |
| Previously seen mate no longer found | 1 | 0 |
| New opposing mate signal | 1 | 18 |

Cheap Steak produced 13 drops of at least 200 CP in 565 comparable moves (2.3%). Limited Stockfish produced 47 in 558 comparable moves (8.4%). These were actual search errors at the tested settings. The engine did not deliberately introduce mistakes. Finite-depth assessments can change on deeper review.

## Comparison with the earlier fast 100-game benchmark

| Metric | Earlier 75 ms/move run | Current 5+0 run |
|---|---:|---:|
| Games | 100 | 20 |
| Wins/losses/draws | 76/22/2 | 19/1/0 |
| Score | 77% | 95% |
| Stockfish nominal target | 1448 | 1448 |
| Independent analysis budget | 10,000 nodes/position | 100,000 nodes/position |

The earlier fast benchmark was completed before the instruction to use ordinary chess clocks. The two runs differ in their time controls, sample sizes, and post-game analysis budgets, so they are not an apples-to-apples strength improvement experiment. Longer real search gave Cheap Steak substantially more time and it scored better in this series. Its source code remained v0.3.

## Reproduction

- Engine: Sirco Cheap Steak v0.3, compiled C++17 with optimization and pthread support. No site integration, human impersonation, or deliberate error injection.
- Opponent: Stockfish dev-20261226-2ff5946d, one thread, UCI_LimitStrength enabled, fixed UCI_Elo = 1448.
- Standard initial positions; alternating Sirco color, 10 games each color; up to eight independent boards run concurrently. Time is never accelerated. A safety ply cap of 1,000 was not reached. All games ended by checkmate.
- Independent Stockfish validation and 100,000-node analysis after completion. The archive includes raw per-game time, move and evaluation data.

    make
    node scripts/calibrate-clock.mjs --stockfish /path/to/stockfish --games 20 --base-minutes 5 --elo 1448 --out data/baseline-reproduction.json
    python3 scripts/analyze-moves.py --stockfish /path/to/stockfish --match data/baseline-reproduction.json --nodes 100000 --out data/baseline-reproduction-analysis.json

These commands run an equivalent reference series with the current balanced engine; the archived 0.3 run used the earlier engine and runner. The original match records and analysis are preserved under [benchmarks/baseline](../../benchmarks/baseline/).
