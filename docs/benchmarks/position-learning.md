# 0.3.3 position-evaluation candidate

The default 0.3.2 engine remains available. The separate 0.3.3 candidate is
trained on board positions extracted from public chess games, using independent
reference scores rather than human move prediction, identity, rating or timing.
It implements a bounded correction to the original balanced static evaluation;
the other four strategies retain their original evaluations.

## Corpus and training

The [Chess Game Dataset (Lichess)](https://www.kaggle.com/datasets/datasnaek/chess)
is CC0. The sample was retrieved from the [public CSV mirror](https://github.com/Tanvib24/chess-outcome-prediction/blob/main/data/games.csv), blob
`21bbb99067886a2a6eec881b99f30621cc2706a4`. Public online ratings in the
selected games ranged from 856 to 2622; the records do not independently verify
the human status or titles of every account. This is a sampled public corpus,
not a representative rating population. Names, timestamps and original game
identifiers are not in the published training rows.

- 2,209 distinct source game records; 268 selected rated games.
- 2,137 unique positions, each checked against Stockfish's complete legal-move
  set. No mismatches. Every position was scored by unrestricted
  Stockfish dev-20261226-2ff5946d at 50,000 nodes with fresh hash.
- Whole-game train/validation/test splits: 160/54/54 games, respectively.
- 118 large-score positions and 97 mate positions excluded from regression;
  1,922 finite-score positions retained.
- Twelve board-only features. Ridge fitting uses training positions; validation
  selects regularization; learned correction bounded to ±250 centipawns.

## Evaluation results

Numbers are position-score errors against the independent engine reference,
not classification of human behavior.

| Split | Positions | Baseline MAE (CP) | Candidate MAE (CP) | Baseline RMSE (CP) | Candidate RMSE (CP) |
|---|---:|---:|---:|---:|---:|
| Training | 1150 | 222.585 | 213.534 | 321.544 | 301.960 |
| Validation | 386 | 197.096 | 198.156 | 275.761 | 268.091 |
| Held-out test | 386 | 213.484 | 206.943 | 298.068 | 283.585 |

The selected ridge setting (1000) improved held-out MAE by 3.06%, but validation
MAE got slightly worse. The actual compiled C++ evaluator independently
reproduced the candidate predictions within 0.5 CP and measured 206.935 CP MAE
and 283.574 CP RMSE on the 386 test positions. All 52 alternative-style
regression comparisons passed.

## Separate World Championship holdout

42 games from the 2016, 2018 and 2021 World Championships, using the
[PGN Mentor game records](https://pgnmentor.com/files.html) mirrored in
[rozim/ChessData](https://github.com/rozim/ChessData/tree/master/PgnMentor).
The FIDE ratings in the records were 2772–2855. There are 200 unique external
positions, with no board-state overlap with the online corpus; all independently
legal-checked and scored at 50,000 nodes. The candidate was not refitted on them.

| Eligible positions | Metric | Baseline | Compiled candidate |
|---:|---|---:|---:|
| 199 | MAE (CP) | 114.432 | 119.116 |
| 199 | RMSE (CP) | 193.523 | 180.504 |

The result is mixed: average absolute error increased, while root-mean-square
error decreased. This does not demonstrate improved playing strength or human
likeness. The candidate remains experimental. It does not inherit the
baseline's rating: the local service rejects rated candidate games and
displays its experimental AI identity. An actual 5+0 opening-turn smoke test
also verified the engine identity, legal move, clock and disclosure checks.

## Reproduction

The labeled datasets and compiled checks are in
[benchmarks/position-learning](../../benchmarks/position-learning/).
Training is reproducible with Python 3 and NumPy:

    python3 scripts/train-position-evaluation.py --labeled benchmarks/position-learning/corpus/labeled.json --header src/engine/position_weights.hpp --report data/new-training-report.json
    make
    make position-candidate

The public CSV can also be imported using scripts/import-position-csv.py;
scripts/prepare-position-corpus.py reconstructs the sampled positions and
scripts/label-position-corpus.py independently scores them with a compatible
Stockfish binary. To reproduce the additional championship check, obtain the
three documented PGN files and run scripts/prepare-championship-holdout.py.
Exact source ranges, game splits, source hashes and all position scores are
recorded in the corpus files.

The candidate is selected explicitly for an unrated, disclosed local service, with
a separate state file, for example:

    ENGINE_BIN=build/sirco-position-candidate STATE_FILE=data/position-candidate-state.json npm start

The separate real-clock reference calibration is reported only after
its completed games are validated.
