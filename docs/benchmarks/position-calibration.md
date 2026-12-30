# Position-evaluation candidate — real-clock reference calibration

Completed unrated local matches under actual 5+0 clocks, using the same explicitly selected three-second presentation target, unrestricted search and balanced strategy. The experimental candidate and original baseline were tested against independently configured Stockfish. Neither game clocks nor time-control durations were accelerated.

**Reference:** Stockfish dev-20261226-2ff5946d. **Completed matches:** 12; **verified move clock records:** 1244.
**Full rule comparisons:** 5055 archived positions and 10 special rule cases; 0 mismatches.

The initial run completed 6 matches before an environment restart interrupted the other 6. Interrupted games are excluded. The missing fixtures were replayed from the standard starting position with fresh full clocks. The original run had twelve concurrent games; the replacement run had six. Host contention and this restart limit comparability; no partial game was counted.

## Results by reference target

| Engine | Stockfish nominal target | W-D-L |
|---|---:|---:|
| candidate | 1960 | 1-0-1 |
| candidate | 2200 | 1-0-1 |
| candidate | 2400 | 1-0-1 |
| candidate | 2600 | 0-0-2 |
| baseline | 2200 | 1-0-1 |
| baseline | 2600 | 0-0-2 |

## Provisional reference fit

| Engine | Games | W-D-L | Nominal fit | Approx. 95% likelihood interval |
|---|---:|---:|---:|---|
| candidate | 8 | 3-0-5 | 2166 | 1852–2456 |
| baseline | 4 | 1-0-3 | 2151 | 1610–2559 |

The fit uses a logistic expected-score model against the nominal reference settings. It is not a verified Lichess, Chess.com or FIDE rating. Intervals are approximate and the limited reference games may not be independent.

## Matched reference settings (2200 and 2600)

| Engine | Games | Score | W-D-L |
|---|---:|---:|---:|
| candidate | 4 | 1/4 | 1-0-3 |
| baseline | 4 | 1/4 | 1-0-3 |

## Independent move-quality analysis

| Engine | AI moves | Mean CP loss | 200+ CP drops |
|---|---:|---:|---:|
| candidate | 405 | 61.5 | 20 |
| baseline | 216 | 44.1 | 6 |

## Actual engine workload on the matched reference targets

| Engine | Mean actual turn (s) | Mean completed search depth | Median reported nodes/second |
|---|---:|---:|---:|
| candidate | 4.939 | 8.65 | 227531 |
| baseline | 4.848 | 8.20 | 213706 |

Actual turn time includes declared presentation waiting; reported nodes/second is approximate (last completed depth, measured response). Different positions and shared-host contention mean these figures do not isolate the cost of the new evaluator.


Unrestricted Stockfish, 100000 nodes/position, one thread. CP losses are nonnegative evaluation drops; mate evaluations counted separately. Move-quality estimates are finite-search numerical changes; mate evaluations are handled separately and comparison across different opponents is descriptive.

## Individual games

| Engine | Reference | Color | Result | Termination | Plies | Duration (s) | Batch |
|---|---:|---|---|---|---:|---:|---|
| candidate | 1960 | white | 1-0 | checkmate | 101 | 544.5 | replacement |
| candidate | 1960 | black | 1-0 | checkmate | 49 | 335.8 | initial |
| candidate | 2200 | white | 1-0 | checkmate | 109 | 553.1 | replacement |
| candidate | 2200 | black | 1-0 | checkmate | 83 | 492.7 | initial |
| candidate | 2400 | white | 0-1 | checkmate | 174 | 601.2 | replacement |
| candidate | 2400 | black | 0-1 | checkmate | 64 | 440.2 | replacement |
| candidate | 2600 | white | 0-1 | checkmate | 124 | 572.2 | initial |
| candidate | 2600 | black | 1-0 | checkmate | 107 | 521.6 | replacement |
| baseline | 2200 | white | 1-0 | checkmate | 71 | 484.8 | initial |
| baseline | 2200 | black | 1-0 | checkmate | 105 | 562.8 | initial |
| baseline | 2600 | white | 0-1 | checkmate | 128 | 568.2 | replacement |
| baseline | 2600 | black | 1-0 | checkmate | 129 | 575.6 | initial |

## Deployment decision

The baseline remains the default. The separately trained candidate's static evaluation results were mixed (online held-out MAE improved, but validation and World Championship MAE worsened). This small shared-host match series does not establish a stable population rating or a proven strength improvement. The service keeps the candidate's experimental identity and prevents inherited rated play.
The training method and complete held-out position records are documented in [position learning](position-learning.md). The raw match and analysis records are in [benchmarks/position-calibration](../../benchmarks/position-calibration/).
