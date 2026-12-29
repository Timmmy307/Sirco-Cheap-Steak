# Chess expertise and time control: research review

This is a literature review of published analyses of human games, not a fresh
download or training run on individual players' game histories. It informs
the testing of a **disclosed AI opponent**, not a human-origin classifier.

## Evidence

- **Chowdhary, Iacopini and Battiston (2023), _Quantifying human performance in chess_.**
  The authors examined approximately 123 million Lichess games involving
  980,000 players; their dataset spans beginners through experts and includes
  titled grandmasters. They distinguish playing expertise from simple opening
  diversity. Lichess uses Glicko-2, so its numbers should not be treated as
  interchangeable with FIDE or nominal engine Elo.
  [Open paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC9902564/).
- **Chang and Lane (2016), _There Is Time for Calculation in Speed Chess,
  and Calculation Accuracy Increases With Expertise_.** Analysis of 100
  speed-chess games challenges the assumption that fast games rely exclusively
  on automatic pattern recognition. Stronger players made fewer errors
  identifiable by brief tactical searches.
  [Abstract](https://pubmed.ncbi.nlm.nih.gov/27029102/).
- **_Time pressure and strategic risk-taking in professional chess_ (2025).**
  This research uses FIDE World Cup games from 2013–2023 and finds that
  limited remaining thinking time affects strategic decisions even among
  professional players.
  [Open-access article](https://doi.org/10.1016/j.jebo.2025.107218).

## Test implications

Chess expertise is multidimensional. A rating is a measure of competitive
performance within a particular rating pool; it is not a unique speed setting.
Time controls and actual remaining time matter at every skill level.
Engine calculation time must be separated from optional, disclosed presentation
time. Test actual clock usage, legal moves, completed games, and independent
move-quality estimates rather than inferring human identity.

Sirco's evaluation retains its existing explicit search-strength profiles and
one uniformly applied, user-selected presentation setting in the benchmark.
No player-identification scoring, personal history imitation, or rating-specific
human-timing distributions are fitted. The references below are nominal engine
settings, not certified human beginner or grandmaster ratings. In particular,
the current official Stockfish limit-strength setting starts at 1320, so
it cannot directly provide a nominal 600-rated reference. See the [Stockfish FAQ](https://official-stockfish.github.io/docs/stockfish-wiki/Stockfish-FAQ.html) for details on the strength options.

[Real-clock rating reference benchmark](rating-reference.md)
