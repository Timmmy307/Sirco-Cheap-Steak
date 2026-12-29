# Sirco Cheap Steak — strategy and postgame review update

## Implemented
- Balanced (original evaluation), Piece activity (mobility and centralization emphasis), and Pawn structure (doubled/isolated and passed pawn evaluation emphasis), explicitly user-selected and disclosed. No random move errors or human-impersonation behavior.
- Original actual chess clocks and disclosed fixed presentation options retained.
- Read-only completed-game review endpoint and replay board in the local demo. Each move records the actual post-move FEN, legal move event labels, real clock time, and available engine search details.
- Alternate strategies are unrated until properly calibrated; the existing reference labels remain historical balanced-engine estimates.

## Verification

The 0.3.1 engine compiled with C++17 and warning flags; Node modules and inline demo script passed syntax checks. On five test positions the balanced evaluation matched the original executable exactly. Alternate strategies gave genuinely different evaluation values on some positions; these are chess evaluation checks, not human-style scores.

Three opening-turn smoke checks used actual 5+0 clocks and the existing explicit three-second presentation preference. Each match played e2e4 and the AI's legal reply, then the opponent resigned. These are not completed competitive benchmarks.

| Preference | Actual AI move | Actual turn | Search response |
|---|---|---:|---:|
| Balanced | g8f6 | 3.001 s | 3.60 ms |
| Piece activity | g8f6 | 3.000 s | 1.81 ms |
| Pawn structure | g8f6 | 3.000 s | 4.06 ms |

All six recorded plies were independently legal-checked by Stockfish. Clock accounting, saved replay positions, style disclosure, completed-game review, invalid-style rejection, and rejection of uncalibrated rated matches passed.

In this position all three strategies chose the same move. Their static evaluations differ elsewhere, but no claim is made that they play distinctive openings or achieve a particular Elo. This initial smoke check did not run full matches. The subsequent [six-game real-clock strategy reference test](strategy-reference.md) reports full matches and independent move-quality analysis. The existing five real-clock timing games and earlier twenty-game reference benchmark are preserved as historical evidence.

The partner service remains a local disclosed-AI demonstrator; no external site has been integrated.

Raw verification data: [benchmarks/strategy](../../benchmarks/strategy/).
