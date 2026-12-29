# Sirco Cheap Steak 0.3.2 — chess personalities and clock protection

Two genuine new chess-evaluation preferences: King safety and Endgame technique. The prior three preferences and restricted-search strength options remain. No intentional move-error injection, player-history imitation, identity simulation, or rating-specific human timing model is included.

## Verified implementation

- 6 balanced static evaluations match the previous engine binary.
- 25 color-symmetry comparisons passed. New evaluation terms react in the intended directions and a forced legal move is returned correctly.
- Five actual 5+0 opening-turn and completed replay smoke tests passed; opponents resigned afterwards. They are not counted as competitive games.
- 14 presentation-budget arithmetic/configuration checks passed.
- Low-clock real-time check passed: 2175 ms before the request and 1886 ms left after its legal move, with no optional presentation wait.
- 3799 recorded positions and 10 special rule cases matched Stockfish's legal move generation; 0 mismatches.

## Actual 5+0 games against Stockfish nominal 1960

Both games used the same explicit 3-second presentation target, with the new cap on optional wait, genuine clock accounting, and unrestricted Sirco search. One game per new style, opposite colors. No game was accelerated.

| Style | Sirco color | Result | Termination | Plies | Duration (s) | mean CP loss |
|---|---|---|---|---:|---:|---:|
| king-safety | white | 0-1 | checkmate | 64 | 385.5 | 80.8 |
| endgame | black | 0-1 | checkmate | 86 | 508.5 | 24.6 |

## Limitations

Independent review uses finite-search evaluations, not official blunder labels. One game per style is not a strength calibration or a human-origin test. This is an engine update and test, not human-game training. Existing reference rating figures are historical and provisional. The updated time-budget policy changes calculation allowance and optional presentation waiting; it does not alter the game clock.

See [raw benchmark data](../../benchmarks/personality-update/) and the [operation guide](../guide.md).
