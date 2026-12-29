# Research notes: approachable, disclosed chess opponents

The goal is to create an enjoyable opponent for an authorized platform's opt-in AI matches, not to simulate a person's identity. Human-origin detection is not a suitable evaluation target.

## Evidence

- [Project Maia, Microsoft Research](https://www.microsoft.com/en-us/research/project/project-maia/): modeling decisions at a given skill is a different research target from selecting the strongest chess move. Rating-appropriate challenge is valuable for coaching and enjoyable games.
- [Maia-2, NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/250190819ff1dda47cd23cecc0c5a69b-Abstract-Conference.html): ability-aware models can support a range of player strengths; learning is nonlinear. A rating should not rise by an artificial fixed amount after every game.
- [Chang & Lane, 2016, American Journal of Psychology](https://pubmed.ncbi.nlm.nih.gov/27029102/): their speed-chess analysis found that expertise and accuracy are related, while calculation time varies substantially. We therefore measure genuine engine calculation on actual clocks rather than generating artificial wait times.
- [Lichess open game database](https://database.lichess.org/): public game datasets include ratings and, where available, clocks and evaluations. A future study could compare aggregate error rates by rating and time control, excluding bot games and avoiding individual profiling. No Lichess human-game dataset was downloaded or analyzed in this release.

## What this implementation does

Separate measured opponent strength (reference matches), move quality (independent evaluations), and actual computational timing (wall clock). The reference rating system is provisional and not interchangeable with another site's rating pool. Search constraints reduce computational strength; no hidden intentional errors, social histories, or synthetic human timing are generated. The evaluation candidate learns a static correction from **completed engine games** and is scored on withheld games before deployment. An improvement in evaluation prediction does not guarantee stronger play. A properly controlled, real-clock A/B match is needed before promoting the candidate.

## Later presentation update
The 3s/6s preference is a fixed, explicitly disclosed UI/service presentation minimum. It is not derived from human timing distributions. The original engine and strength calibration remain intact; all waits are logged separately.

## Time pressure and real clocks

- [Time Spent Thinking in Online Chess Reflects the Value of Computation (Cognitive Science, 2025)](https://pmc.ncbi.nlm.nih.gov/articles/PMC12553403/) reports aggregate findings from more than 12 million online games: decision time is related to the costs and benefits of further computation.
- [Chang & Lane (2016)](https://pubmed.ncbi.nlm.nih.gov/27029102/) examined 100 speed-chess games and found that calculation remains important despite time constraints.
- The engineering implication used here is to prioritize clock-safe computation over optional presentation waits. The engine already allocates actual search time from its real remaining clock. The presentation minimum is fixed and is cut short or skipped to preserve the clock reserve. No human-game clock distributions, individual histories, or anti-detection targets were fitted. These are published aggregate findings, not a claim that we independently analyzed 12 million games.
