#!/usr/bin/env python3
"""Create a factual reference-game report from completed test records."""
import argparse,json
from pathlib import Path
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True,help='Folder with aggregate summary, analysis and legality results')
    parser.add_argument('--out',type=Path,required=True)
    a=parser.parse_args()
    def load(name):return json.loads((a.data/name).read_text())
    summary=load('summary.json');review=load('analysis.json');legality=load('legality-results.json')
    assert review['independentLegalityCheck']['verifiedPlies']==summary['verifiedClockPlies']
    assert legality['passed']
    out=['# Strategy reference test — real 5+0','',
         'Six completed full-strength games through the local disclosed AI service, two per strategy with one game as each color. Stockfish was limited to the same nominal 1960 reference rating for every game. All clocks ran in real time; no fixed per-move search-time substitution or clock acceleration. The explicitly selected 3-second presentation minimum was in use, and calculation and presentation time are reported separately. Games ran concurrently on one host, so processor contention can affect timing.','',
         f"**Completed:** {summary['completedGames']} games; **verified** {summary['verifiedClockPlies']} recorded moves for clock accounting and independent Stockfish legality.",
         f"**Full legal-set checks:** {legality['totalRecordedPositions']} recorded positions plus {len(legality['specialCases'])} special rule/perft cases; {len(legality['mismatches'])} mismatches.",
         '',
         '| Strategy | W-D-L | Mean actual AI turn | Mean calculation | Mean presentation wait |',
         '|---|---:|---:|---:|---:|']
    for p in summary['profiles']:
        out.append(f"| {p['style']} | {p['wins']}-{p['draws']}-{p['losses']} | {p['aiActualTurn']['meanMs']/1000:.3f}s | {p['aiCalculation']['meanMs']/1000:.3f}s | {p['aiDisclosedPresentationWait']['meanMs']/1000:.3f}s |")
    out+=['','## Individual matches','','| Strategy | Sirco color | Result | Termination | Plies | Duration (s) |','|---|---|---|---|---:|---:|']
    for p in summary['profiles']:
        for g in p['games']:
            out.append(f"| {p['style']} | {g['color']} | {g['result']} | {g['termination']} | {g['plies']} | {g['wallTimeMs']/1000:.1f} |")
    out+=['','## Independent move-quality analysis','',
          'Unrestricted Stockfish reviewed all recorded positions after the games at 100,000 nodes per position. Numerical centipawn (CP) loss is a finite-search estimate, not an official mistake or blunder classification. Mate-valued positions are handled separately. No human-origin classification is attempted.','',
          '| Strategy | AI comparable moves | AI mean CP loss | AI 100+ CP drops | AI 200+ CP drops | Reference mean CP loss |',
          '|---|---:|---:|---:|---:|---:|']
    for p in summary['profiles']:
        ids={g['game'] for g in p['games']};games=[g for g in review['games'] if g['game'] in ids]
        def vals(which):return [r['cpLoss'] for g in games for r in g['moves'] if r['engine']==which and r['cpLoss'] is not None]
        own,ref=vals('study'),vals('stockfish')
        out.append(f"| {p['style']} | {len(own)} | {sum(own)/len(own):.1f} | {sum(x>=100 for x in own)} | {sum(x>=200 for x in own)} | {sum(ref)/len(ref):.1f} |")
    forfeits=[(p['style'],g) for p in summary['profiles'] for g in p['games'] if g['termination']=='time-forfeit' and (g['result']=='0-1' if g['color']=='white' else g['result']=='1-0')]
    if forfeits:
        out+=['','## Clock-management finding','']
        for style,g in forfeits:
            out.append(f"The {style} engine lost a {g['plies']}-ply game on time. This is a genuine clock-management weakness in extended games; the earlier low-clock single-turn test did not guarantee survival of a full match. Engine timing was not changed in this benchmark.")
    out+=['','## Limitations','','Two games per strategy are insufficient for a new Elo estimate or a statistically reliable ranking. The prior balanced rating is a nominal-reference estimate, not a verified human-pool rating. All timing telemetry describes a disclosed engine presentation preference and actual computation, not a model of human behavior. The test did not use any external chess account or change the engine’s move selection.']
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text('\n'.join(out)+'\n');print('\n'.join(out))
if __name__=='__main__':main()
