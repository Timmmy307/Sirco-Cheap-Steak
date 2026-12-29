#!/usr/bin/env python3
"""Aggregate completed real-clock game records. Does not play or simulate matches."""
import json, math, statistics, sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'benchmarks'/'calibration'
runs=root/'runs'
for depth in (1,3):
    records=[json.loads(path.read_text()) for path in sorted(runs.glob(f'depth-{depth}-game-*.json'))]
    if not records: continue
    games=[{**game,'game':i} for i,rec in enumerate(records,1) for game in rec['games']]
    reference=records[0]['rating']['initial']
    wins=sum(g['result']==('1-0' if g['studyColor']=='white' else '0-1') for g in games)
    draws=sum(g['result']=='1/2-1/2' for g in games)
    losses=len(games)-wins-draws
    score=(wins+draws/2)/len(games)
    perf=round(reference+400*math.log10(score/(1-score))) if 0<score<1 else None
    def timing(who):
        times=[r['actualWallMs'] for g in games for r in g['moveData'] if r['engine']==who]
        return {'moves':len(times),'averageSeconds':round(statistics.mean(times)/1000,4),'medianSeconds':round(statistics.median(times)/1000,4)}
    result={'engine':records[0]['engine'],'stockfish':records[0]['stockfish'],'timeControl':records[0]['timeControl'],
            'referenceTarget':reference,'games':games,
            'summary':{'completedGames':len(games),'wins':wins,'draws':draws,'losses':losses,'score':score,'performanceEstimate':perf,
            'totalPlies':sum(g['plies'] for g in games),'sircoTiming':timing('study'),'stockfishTiming':timing('stockfish'),
            'wallTimePerMatchSeconds':[round(r['summary']['wallTimeMs']/1000,3) for r in records]},
            'limitation':'Only four planned games per depth, not a population rating. Stockfish target is nominal. 0% or 100% scores have no finite logistic performance estimate.'}
    (root/f'depth-{depth}.json').write_text(json.dumps(result,indent=2)+'\n')
    print(depth,json.dumps(result['summary']))
