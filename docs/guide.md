# Operation and integration guide

Local, disclosed AI opponents for an authorized matchmaking platform. The C++ engine is the 0.3.2 UCI engine, an update to the original v0.3 line. No account login, external site automation, or human identity simulation is included. The local demo offers explicit optional fixed presentation pacing; it is disclosed, separately logged, and not a model of human behavior.

## Run locally

Requires a C++17 compiler, make, and Node.js 20+.

    make
    npm start

Open http://127.0.0.1:8766 to try a real 5+0 match. The UI explicitly identifies the opponent as an AI and offers an optional 3-second or 6-second presentation target, or no pacing. The browser demo defaults to the 3-second option; the API defaults to off for backward compatibility. Data is saved to data/state.json. Set STATE_FILE to use a different local file. The service listens only on loopback; a partner's authenticated backend can proxy authorized calls. Optional BOT_API_KEY protects HTTP calls (the bundled browser demo is intended for unauthenticated loopback use).

## Integration contract

All bodies are JSON. Setting acceptBotOpponent to true records that the AI was disclosed to the player. The caller must display the bot identity and use the explicit bot match flow. The partner should keep human-only rated matchmaking separate unless its rules explicitly allow bot games.

| Endpoint | Purpose |
|---|---|
| GET /v1/health | Service status |
| GET /v1/bots | Identity, rating provenance, strength cap, UTC availability and capacity |
| GET /v1/matches | Persistent match records |
| POST /v1/matches | Start a disclosed local match |
| GET /v1/matches/{id} | Board position, legal moves, current clocks, result |
| POST /v1/matches/{id}/opponent-move | Submit legal UCI move from opponent |
| POST /v1/matches/{id}/bot-move | Calculate bot's next move on its real clock |
| POST /v1/matches/{id}/resign | Opponent resigns |
| GET /v1/matches/{id}/review | Completed-game review and replay |

Create a match:

    curl -s http://127.0.0.1:8766/v1/matches -H 'content-type: application/json' -d '{"botId":"cheap-steak-club","botColor":"black","opponent":{"kind":"human"},"acceptBotOpponent":true,"baseMs":300000,"incrementMs":0}'

Submit opponent move:

    curl -s http://127.0.0.1:8766/v1/matches/MATCH_ID/opponent-move -H 'content-type: application/json' -d '{"move":"e2e4"}'

Then request the bot turn:

    curl -s http://127.0.0.1:8766/v1/matches/MATCH_ID/bot-move -H 'content-type: application/json' -d '{}'

Use the returned server state as authoritative. Requests must alternate by turn and are serialized per match. Actual turn duration includes waiting for the request and actual calculation. Servers should request the bot move promptly; dropped requests leave the real clock running. The response includes the UCI move, actual turn duration, returned search depth and nodes, optional separately measured presentation wait, and updated clocks. The service validates legal moves before applying them. The service's local draw policy automatically recognizes claimable threefold and 50-move draws, plus stalemate and insufficient material; timeout adjudication is simplified and should be reconciled with the partner's official game rules.

## Rating and availability

The unrestricted Cheap Steak reference estimate is approximately 1960 from the existing 20-game 5+0 benchmark against Stockfish's nominal setting of 1448. It is not a verified human-pool rating. Two restricted-search configurations have preliminary reference estimates of 1129 (1/4 versus Stockfish nominal 1320) and 1448 (2/4 versus nominal 1448). Estimates are based on only four games each and have substantial uncertainty. The public opponent selector displays Elo estimates, not numbered levels. No artificial Elo increases are generated. For local reference-engine matches with a trusted reference rating, set rated: true and opponent.kind: reference-engine with referenceRating. Updates apply K=32 Elo to actual completed results. Human demo matches are unrated.

The service uses explicit UTC availability windows and capacity in `src/service/profiles.json`; no fake personal history or absence is generated. The adapter may pick an available bot by a measured rating and call this service only after the user accepts a bot opponent. Keep an authorized server-side mapping from partner match IDs to local match IDs. The actual partner network contract is not supplied yet; this service does not connect to an external site.

## Limitations

This is a local single-process demonstrator; use an authenticated partner backend and a transactional database/queue for a multi-server production deployment. Availability windows do not interrupt active matches. The rating estimates are not interchangeable with external chess rating pools. This demo supports standard chess and defaults to queen promotion; other promotion choices are supported by the UCI move API. See [baseline benchmark](benchmarks/baseline.md) for the real-clock reference run.

## Evaluation learning

`src/engine/engine_candidate.cpp` is a separate, buildable learning candidate. The original deployed engine remains unchanged. It uses coefficients fitted on independently analyzed completed reference games, not fabricated progression. The fitted correction is bounded to ±300 centipawns. The whole-game held-out test contains 254 positions; static evaluation MAE improved from 147.06 to 144.16 CP, and RMSE from 200.69 to 186.75 CP. Validation RMSE increased, so results are mixed, and no playing-strength improvement is established. See [learning results](../benchmarks/baseline/learning-report.json).

Build with:

    make candidate
    mkdir -p data

The trainer uses NumPy for offline fitting. It takes the matching match history and move review, keeps whole games separate, tunes regularization on validation games, and reports a separate test split:

    python3 scripts/train-evaluation.py --engine ./build/sirco-candidate --match benchmarks/baseline/matches.json --analysis benchmarks/baseline/analysis.json --header src/engine/learned_weights.hpp --report data/learning-report.json
    make candidate

Use the original baseline and candidate in separate batches with `scripts/calibrate-clock.mjs`, identical reference target and clock settings, alternate colors, and compare actual results. Do not deploy the candidate on the basis of static evaluation alone. Additional completed games may be added to the training dataset after independent review; don't reuse the same holdout repeatedly for tuning.

See [calibration](benchmarks/calibration.md) for the previous unpaced match evidence and [research](research.md) for context; [pacing](benchmarks/pacing.md) covers the paced service. The included calibration and analysis data are engine-game records, not human-player datasets.

## Explicit AI presentation pacing (new)

Pacing changes presentation only, not the C++ move selection or search limits. This is intentionally a fixed, visible accessibility/gameplay preference, not a human-timing simulator.

- GET /v1/bots returns `presentationPaces` and the clock reserve.
- POST /v1/matches accepts `paceMode`: `off` (API default), `3s` or `6s`. Selection is immutable for that match. The UI displays the preference and AI identity.
- The target is measured from the beginning of the AI's turn, not added on top of calculation. In 0.3.2 the wait is limited by the actual remaining clock with a fixed 3-second reserve and a maximum of one-sixteenth of the remaining clock; if calculation already exceeds the target, no presentation wait is added. Real time continues running during the wait. No random delays, opponent modeling, artificial mistakes, or human-likeness classifier are used.
- GET match reports `botPhase` during the active request: calculating, presentation-pacing, or applying. Every bot move records `actualTurnMs`, `search.actualSearchResponseMs`, `search.presentationPacing.plannedWaitMs` and `search.presentationPacing.actualWaitMs`.
- Paced matches are unrated in this demo. Existing reference estimates are from the unpaced baseline; a future series must separately calibrate the paced settings. The service rejects combining pacing with rated reference updates.
- The wait cannot prevent a flag caused by computation, a stalled client, OS scheduling, or network overhead. The authoritative clock still applies.

Example with fixed pacing:

    curl -s http://127.0.0.1:8766/v1/matches -H 'content-type: application/json' -d '{"botId":"cheap-steak-club","botColor":"black","opponent":{"kind":"human"},"acceptBotOpponent":true,"baseMs":300000,"incrementMs":0,"paceMode":"3s"}'

Use the actual local reference test with service running:

    node scripts/paced-service-benchmark.mjs 8766 cheap-steak-club 1448 white 3s /path/to/stockfish data/reference/depth-3-white.json

The benchmark uses loopback only, real 5+0 service clocks and independent Stockfish. Run separate games for each color. Each board can last up to approximately ten minutes. The included benchmark records and timing summary contain the actual results.

### Verification commands

With a fresh local test server and free capacity:

    npm test
    node tests/verify-pacing-service.mjs 8766
    node tests/verify-low-clock.mjs 8766

The first command checks only configuration and arithmetic; the second runs real 5+0 opening-turn smoke checks. The third deliberately permits a real five-minute clock to reach its final seconds before testing a legal move, so allow about five minutes. It is not a rated match. Do not run these commands against production game state. For the full reference matches, run the benchmark runner per profile/color and then use the analysis tools in `scripts/`.

The original release's independent review was executed as two batches (restricted profiles and unrestricted profile), then joined with `scripts/merge-independent.py`; a single review of the aggregate is also equivalent in purpose. All analysis is after game completion and does not change match clock speed.

## Strategic preferences and postgame review (service 0.5)

The original balanced static evaluation is preserved in the 0.3.2 engine. The local demo lets the player choose an explicitly displayed AI strategy: Balanced, Piece activity, Pawn structure, King safety, or Endgame technique. The alternative strategies alter genuine static chess evaluation terms, not timing, random mistakes, or human-behavior imitation. Their ratings have not been independently calibrated; they cannot update the existing balanced reference rating.

- GET /v1/bots returns a `styles` list.
- POST /v1/matches accepts `style`: `balanced` (default), `activity`, `structure`, `king-safety`, or `endgame`. The selection is fixed for the duration of a match and visible in the bot record. Non-balanced matches must be unrated. Old API clients default to balanced.
- In the bundled UCI engine, the fixed option is `setoption name Style value Balanced|Activity|Structure|KingSafety|Endgame`. Changing it clears search caches.
- GET /v1/matches/{id}/review returns a completed-game record with actual positions, captures, checks, promotions, castling, real turn times and search depth when available. It rejects active matches. The local demo can step through the recorded positions after the game has ended. The engine's own search scores are not independent error grades.
- The existing pacing options and actual 5+0 clock accounting remain; the 0.3.2 update bounds optional presentation delay more conservatively.
- See [strategy verification](benchmarks/strategies.md) and [raw checks](../benchmarks/strategy/) for the new static and actual-clock smoke checks. Earlier calibration and pacing reports pertain to the original balanced engine and original test runs, not to the alternative strategies. The subsequent [six-game real-clock strategy reference test](benchmarks/strategy-reference.md) records independent game analysis and a clock-management failure; alternate strategies remain uncalibrated.

The optional learning candidate remains a separate experimental build and does not implement the new Style option. The service uses the balanced configuration of the current engine by default.

### Reproduce a strategy reference match

Run the service locally, then use an official compatible Stockfish binary and select one explicit strategy. The final optional argument is one of the five documented style IDs:

    node scripts/paced-service-benchmark.mjs 8766 cheap-steak 1960 white 3s /path/to/stockfish data/reference/activity-white.json activity

This is a full real 5+0 reference game, not a timed simulation. Use separate games with Black and White for each selected strategy.

Full rule comparisons against independent Stockfish are also available:

    python3 tests/verify-legality.py --stockfish /path/to/stockfish

This compares complete legal move sets in archived positions and perft counts in special rule positions; it does not play or accelerate a game.


## Rating-reference benchmark

See the [research review](benchmarks/chess-skill-research.md) and [rating-reference report](benchmarks/rating-reference.md).
To reproduce the eight local games, provide a compatible Stockfish binary and a new output folder:

    bash scripts/run-rating-reference.sh /path/to/stockfish data/new-rating-test

This uses the existing explicit AI strength configurations, balanced strategy,
the same disclosed presentation preference, and real 5+0 clocks for every
board. It does not connect to an external chess account. The four target
ratings are nominal Stockfish settings, not human-pool ratings. The current
binary's limit-strength setting does not support a nominal 600 target.

After completion, independently review each run:

    mkdir -p data/new-rating-test/review
    for rating in 1320 1448 2200 2600; do
      for color in white black; do
        python3 scripts/analyze-moves.py --stockfish /path/to/stockfish --match "data/new-rating-test/$rating-$color.json" --nodes 100000 --out "data/new-rating-test/review/$rating-$color.json"
      done
    done
    python3 tests/verify-legality.py --stockfish /path/to/stockfish --extra-match benchmarks/strategy/reference-5plus0/matches.json --extra-match data/new-rating-test/aggregate/matches.json --out data/new-rating-test/aggregate/legality-results.json
    python3 scripts/report-ratings.py --data data/new-rating-test/aggregate --reviews data/new-rating-test/review --out data/new-rating-test/report.md

The review evaluates completed positions only; it does not accelerate or replay games.


## 0.3.2 chess personalities and clock protection

King safety adds a pawn-shelter and open-file evaluation term scaled by opposing
attacking material. Endgame technique emphasizes king centralization and king
support of friendly pawns in low-material positions. These are deterministic
chess evaluation preferences, not injected errors. The balanced static
evaluation remains unchanged on the tested positions. Existing reference
ratings were measured on earlier engine versions and remain historical,
provisional estimates. Both new strategies are unrated.

Calculation receives a clock budget reduced by measured adapter startup time
and a small overhead reserve; the actual game clock is not adjusted. The engine
checks its deadline at root move boundaries and immediately resolves positions
with only one legal move. Optional presentation pacing is time charged to the
real AI clock and is bounded by the remaining clock. It is not an Elo-dependent
human timing model.

See [implementation and test results](benchmarks/personality-update.md).

The new full-game test can be reproduced with two games against the same
nominal Stockfish target and the same explicit presentation setting:

    node scripts/paced-service-benchmark.mjs 8766 cheap-steak 1960 white 3s /path/to/stockfish data/personality-update/king-safety-white.json king-safety
    node scripts/paced-service-benchmark.mjs 8766 cheap-steak 1960 black 3s /path/to/stockfish data/personality-update/endgame-black.json endgame

These are actual 5+0 games. In a separate shell, run
`python3 tests/verify-evaluation-styles.py`, `npm test`, and the existing
`tests/verify-strategies.mjs` and `tests/verify-low-clock.mjs` scripts
against a fresh local test service. The last script permits an actual five-minute
clock to run down before issuing the move request.

After saving the two complete match records and checks, prepare the aggregate:

    python3 scripts/report-personality-update.py --runs data/personality-update --checks data/personality-update/aggregate --prepare
    python3 scripts/analyze-moves.py --stockfish /path/to/stockfish --match data/personality-update/aggregate/matches.json --nodes 100000 --out data/personality-update/aggregate/analysis.json
    python3 tests/verify-legality.py --stockfish /path/to/stockfish --extra-match benchmarks/strategy/reference-5plus0/matches.json --extra-match benchmarks/rating-reference/matches.json --extra-match data/personality-update/aggregate/matches.json --out data/personality-update/aggregate/legality-results.json

Put the static evaluation and service smoke results in the aggregate folder
as evaluation-checks.json and service-checks.json, and supply the low-clock
result when generating the final Markdown report:

    python3 scripts/report-personality-update.py --runs data/personality-update --checks data/personality-update/aggregate --low-clock data/test-results/high-strength/low-clock-result.json --out data/personality-update/report.md

The numeric analysis is postgame evaluation, not an accelerated chess game.


## 0.3.3 position-evaluation candidate

The separate candidate is built with `make position-candidate`; it shares
the latest baseline source and applies a bounded learned residual only to
balanced evaluations. Its training input consists of board positions from
public games labeled by independent Stockfish evaluation. See
[position learning and held-out results](benchmarks/position-learning.md).

The default remains the 0.3.2 engine. To select the candidate for a disclosed,
unrated local match service, use a separate state file:

    ENGINE_BIN=build/sirco-position-candidate STATE_FILE=data/position-candidate-state.json npm start

The service reads the actual UCI engine name, includes it in bot identity and
move telemetry, hides baseline-rated estimates for other engine versions,
and rejects rated matches for experimental engines.
