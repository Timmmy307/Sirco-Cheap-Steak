#!/usr/bin/env python3
"""Generate a human-readable report from the actual completed benchmark records."""
from pathlib import Path
import json
repo=Path(__file__).resolve().parents[1]
root=repo/'benchmarks'/'pacing'
load=lambda path:json.loads((root/path).read_text())
summary=load('timing-summary.json')
analysis=load('analysis.json')
smoke=load('verification/smoke-results.json')
safety=load('high-strength/low-clock-result.json')
assert analysis['independentLegalityCheck']['verifiedPlies']==summary['totalClockVerifiedPlies']
assert safety['passed'] and safety['presentationPacing']['actualWaitMs']==0
head=f"""# Sirco Cheap Steak — disclosed AI pacing, actual 5+0 testing

## What changed

The local bot service offers explicitly labeled fixed 3-second and 6-second minimum AI turns (or off). The C++ engine is unchanged; existing Elo estimates relate to the unpaced baseline. Presentation pacing runs only in the local, disclosed AI service, counts against the real AI clock, and is omitted when calculation already reaches the minimum or the real clock is too low. It is not a human-behavior or account-impersonation model.

## Complete real-clock reference matches

{summary['totalCompletedGames']} complete 5+0 matches through the local HTTP API, with actual 300,000 ms on each side and no increments, no accelerated time. The lower-strength profiles played two games each, one per color; the unrestricted profile played one exploratory game against Stockfish set to nominal 1960. Each match is unrated to avoid mixing paced and unpaced Elo estimates. All {summary['totalClockVerifiedPlies']} recorded moves passed exact per-move clock accounting and independent Stockfish legal-move verification. The game result is not a human-pool rating.

| Search cap | SF nominal target | W-D-L | AI turns | Mean turn (s) | Median turn (s) | Min–max turn (s) | Mean calculation (ms) | Mean presentation wait (s) |
|---|---:|---|---:|---:|---:|---:|---:|---:|
"""
rows=[]
def secs(ms):return f'{ms/1000:.3f}'
for p in summary['profiles']:
    t=p['botTurnMs'];a=p['botSearchMs'];w=p['botPresentationWaitMs']
    rows.append(f"| {p['depthCap'] or 'Unrestricted'} | {p['referenceTarget']} | {p['wins']}-{p['draws']}-{p['losses']} | {t['count']} | {secs(t['meanMs'])} | {secs(t['medianMs'])} | {secs(t['minMs'])}–{secs(t['maxMs'])} | {a['meanMs']:.2f} | {secs(w['meanMs'])} |")
out=head+'\n'.join(rows)+'\n\n| Search cap | Sirco color | Result | Termination | Plies | Actual duration (s) |\n|---|---|---|---|---:|---:|\n'
for p in summary['profiles']:
    for g in p['games']:
        out+=f"| {p['depthCap'] or 'Unrestricted'} | {g['color']} | {g['result']} | {g['termination']} | {g['plies']} | {secs(g['wallTimeMs'])} |\n"
out+='\nThe full-strength test is only one game, and the two restricted profiles only two games each. Four restricted games ran in parallel; the unrestricted match and clock check overlapped, so computational timing can depend on CPU load. The results are not a new Elo calibration. Earlier unpaced matches gave mean engine response times of 1.8 ms (depth 1), 14.4 ms (depth 3), and 5.53 s (unrestricted); those values timed the search response rather than the whole local service turn. The new logs separate genuine calculation from fixed optional waiting.\n\n'
out+='## Independent move quality\n\nUnrestricted Stockfish reviewed every recorded position at 50,000 nodes per position, using perft-1 legality checks before each move. CP drops are numerical finite-search measurements, not official mistake labels or evidence of human likeness.\n\n| Configuration | AI CP-comparable moves | Mean CP loss | 50+ CP | 100+ CP | 200+ CP | SF CP-comparable moves | SF mean CP loss |\n|---|---:|---:|---:|---:|---:|---:|---:|\n'
for p in summary['profiles']:
    ids={g['game'] for g in p['games']};games=[g for g in analysis['games'] if g['game'] in ids]
    def metrics(which):
        rows=[r for g in games for r in g['moves'] if r['engine']==which and r['cpLoss'] is not None];vals=[r['cpLoss'] for r in rows]
        return len(vals),round(sum(vals)/len(vals),1) if vals else None,*[sum(x>=n for x in vals) for n in (50,100,200)]
    a=metrics('study');b=metrics('stockfish')
    out+=f"| {p['depthCap'] or 'Unrestricted'} | {a[0]} | {a[1]} | {a[2]} | {a[3]} | {a[4]} | {b[0]} | {b[1]} |\n"
out+='\n## Actual opening-turn smoke checks\n\nThese are single-move tests on separate real 5+0 boards, not completed-game benchmarks. All three used the same depth-1 opening choice.\n\n| Presentation option | Actual AI turn (s) | Search response (ms) | Actual wait (s) |\n|---|---:|---:|---:|\n'
for m in smoke['modes']:
    out+=f"| {m['mode']} | {secs(m['actualTurnMs'])} | {m['searchResponseMs']:.3f} | {secs(m['presentationPacing']['actualWaitMs'])} |\n"
out+=f"""
The API rejected missing AI acknowledgment, invalid pacing, and attempts to combine pacing with the existing unpaced reference-rating updates. The in-progress presentation phase was visible during both paced tests.

## Severe clock-pressure verification

A separate unrestricted bot game used a real 5+0 clock. The test deliberately waited for the actual clock to reach approximately 2.2 seconds, then requested one legal bot move while the 6-second presentation preference was selected. This is a deadline safety check, not a match result or a model of a player.

- Clock available before move request: **{safety['clockBeforeMs']} ms**
- Actual search response: **{safety['searchResponseMs']:.2f} ms**
- Presentation wait: **{safety['presentationPacing']['actualWaitMs']} ms**
- Clock remaining after move: **{safety['clockAfterMs']} ms**
- Move: {safety['move']}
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
"""
(repo/'docs'/'benchmarks'/'pacing.md').write_text(out)
print(out)
