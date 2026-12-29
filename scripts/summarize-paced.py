#!/usr/bin/env python3
"""Aggregate completed real service matches and verify clock accounting, not human likeness."""
import json, statistics, math
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'benchmarks'/'pacing'
def read(p): return json.loads(p.read_text())
def quantile(xs,p):
    if not xs: return None
    a=sorted(xs); return round(a[min(len(a)-1,round((len(a)-1)*p))],2)
def distribution(xs):
    if not xs: return {}
    return {'count':len(xs),'minMs':round(min(xs),2),'medianMs':round(statistics.median(xs),2),
            'meanMs':round(statistics.mean(xs),2),'p90Ms':quantile(xs,.9),'maxMs':round(max(xs),2)}
records=[]; stats=[]
for depth in (1,3,None):
    expected=1 if depth is None else 2
    paths=sorted((p for p in (root/'high-strength').glob('unrestricted-*.json') if not p.name.endswith('-independent-analysis.json'))) if depth is None else sorted((root/'runs').glob(f'depth-{depth}-*.json'))
    runs=[read(p) for p in paths]
    if len(runs)!=expected: raise SystemExit(f'Expected {expected} completed matches at depth {depth}, found {len(runs)}')
    games=[]
    for run in runs:
        game=run['games'][0]
        if run['timeControl']['baseMs']!=300000 or run['timeControl']['incrementMs']!=0 or run['timeControl']['paceMode']!='3s':raise ValueError('Wrong time control or pace')
        if game['termination']=='safety-ply-cap':raise ValueError('Safety cap not a completed reference game')
        copied={**game,'game':len(records)+1};records.append(copied);games.append(copied)
    if depth is not None and {g['studyColor'] for g in games}!={'white','black'}:raise ValueError('Color imbalance')
    rows=[r for g in games for r in g['moveData']]
    own=[r for r in rows if r['engine']=='study']
    sf=[r for r in rows if r['engine']=='stockfish']
    checks=0
    for g in games:
        clocks={'white':300000,'black':300000}
        for r in g['moveData']:
            if r['clockBeforeMs']!=clocks:raise ValueError('Before-clock mismatch')
            clocks=clocks.copy();clocks[r['side']]-=r['actualWallMs']
            if clocks!=r['clockAfterMs']:raise ValueError('After-clock mismatch')
            if clocks[r['side']]<=0:raise ValueError('Recorded move after flag')
            checks+=1
    wins=sum(g['result']==('1-0' if g['studyColor']=='white' else '0-1') for g in games)
    draws=sum(g['result']=='1/2-1/2' for g in games)
    losses=len(games)-wins-draws
    stats.append({'depthCap':depth,'referenceTarget':runs[0]['referenceTarget'],'wins':wins,'draws':draws,'losses':losses,
        'games':[{'game':g['game'],'color':g['studyColor'],'result':g['result'],'termination':g['termination'],'plies':g['plies'],'wallTimeMs':g['wallTimeMs']} for g in games],
        'verifiedClockRows':checks,'botTurnMs':distribution([r['actualWallMs'] for r in own]),
        'botSearchMs':distribution([r['actualSearchResponseMs'] for r in own]),
        'botPresentationWaitMs':distribution([r['presentationPacing']['actualWaitMs'] for r in own]),
        'stockfishTurnMs':distribution([r['actualWallMs'] for r in sf]),
        'botTurnsUnder1s':sum(r['actualWallMs']<1000 for r in own),
        'botTurnsUnder2_95s':sum(r['actualWallMs']<2950 for r in own),
        'note':f'{len(games)} match(es) only; no new rating estimate.'})
result={'method':'Real 5+0 reference matches through local disclosed bot HTTP API. Clock rows verified exactly; wait and calculation separately measured.',
         'profiles':stats,'totalCompletedGames':len(records),'totalClockVerifiedPlies':sum(s['verifiedClockRows'] for s in stats)}
(root/'matches.json').write_text(json.dumps({'games':records,'summary':result},indent=2)+'\n')
(root/'timing-summary.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
