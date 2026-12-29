# Strategy reference test — real 5+0

Six completed full-strength games through the local disclosed AI service, two per strategy with one game as each color. Stockfish was limited to the same nominal 1960 reference rating for every game. All clocks ran in real time; no fixed per-move search-time substitution or clock acceleration. The explicitly selected 3-second presentation minimum was in use, and calculation and presentation time are reported separately. Games ran concurrently on one host, so processor contention can affect timing.

**Completed:** 6 games; **verified** 701 recorded moves for clock accounting and independent Stockfish legality.
**Full legal-set checks:** 2899 recorded positions plus 10 special rule/perft cases; 0 mismatches.

| Strategy | W-D-L | Mean actual AI turn | Mean calculation | Mean presentation wait |
|---|---:|---:|---:|---:|
| balanced | 1-0-1 | 3.698s | 3.263s | 0.352s |
| activity | 2-0-0 | 5.267s | 4.880s | 0.253s |
| structure | 1-0-1 | 4.938s | 4.273s | 0.550s |

## Individual matches

| Strategy | Sirco color | Result | Termination | Plies | Duration (s) |
|---|---|---|---|---:|---:|
| balanced | white | 0-1 | time-forfeit | 202 | 609.0 |
| balanced | black | 0-1 | checkmate | 94 | 543.2 |
| activity | white | 1-0 | checkmate | 85 | 523.0 |
| activity | black | 0-1 | checkmate | 102 | 546.0 |
| structure | white | 0-1 | checkmate | 90 | 499.2 |
| structure | black | 0-1 | checkmate | 128 | 605.1 |

## Independent move-quality analysis

Unrestricted Stockfish reviewed all recorded positions after the games at 100,000 nodes per position. Numerical centipawn (CP) loss is a finite-search estimate, not an official mistake or blunder classification. Mate-valued positions are handled separately. No human-origin classification is attempted.

| Strategy | AI comparable moves | AI mean CP loss | AI 100+ CP drops | AI 200+ CP drops | Reference mean CP loss |
|---|---:|---:|---:|---:|---:|
| balanced | 144 | 19.6 | 6 | 2 | 34.0 |
| activity | 86 | 33.7 | 8 | 4 | 59.9 |
| structure | 94 | 46.4 | 11 | 2 | 45.6 |

## Clock-management finding

The balanced engine lost a 202-ply game on time. This is a genuine clock-management weakness in extended games; the earlier low-clock single-turn test did not guarantee survival of a full match. Engine timing was not changed in this benchmark.

## Limitations

Two games per strategy are insufficient for a new Elo estimate or a statistically reliable ranking. The prior balanced rating is a nominal-reference estimate, not a verified human-pool rating. All timing telemetry describes a disclosed engine presentation preference and actual computation, not a model of human behavior. The test did not use any external chess account or change the engine’s move selection.
