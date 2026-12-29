#!/usr/bin/env python3
"""Aggregate completed real-clock strategy reference games and validate clock records."""
import argparse,json,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def dist(values):
    if not values:return None
    return {'count':len(values),'meanMs':round(statistics.mean(values),2),'medianMs':round(statistics.median(values),2),'minMs':round(min(values),2),'maxMs':round(max(values),2)}
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--runs',type=Path,default=ROOT/'data/strategy-reference')
    a.add_argument('--out',type=Path,default=ROOT/'data/strategy-reference/aggregate')
    args=a.parse_args()
    profiles=[];allgames=[];reference_id=None
    for style in ('balanced','activity','structure'):
        games=[]
        for color in ('white','black'):
            r=json.loads((args.runs/f'{style}-{color}.json').read_text())
            tc=r['timeControl'];g=r['games'][0]
            assert r['style']==style and r['referenceTarget']==1960 and g['studyColor']==color
            assert tc['baseMs']==300000 and tc['incrementMs']==0 and tc['paceMode']=='3s' and tc['studyDepthCap'] is None
            assert g['termination']!='safety-ply-cap'
            assert g['plies']==len(g['moves'])==len(g['moveData'])
            if reference_id is None:reference_id=r['stockfish']['id']
            assert r['stockfish']['id']==reference_id
            clocks={'white':300000,'black':300000}
            for row,move in zip(g['moveData'],g['moves']):
                assert row['move']==move and row['clockBeforeMs']==clocks
                clocks=clocks.copy();clocks[row['side']]-=row['actualWallMs']
                assert clocks==row['clockAfterMs'] and clocks[row['side']]>0
                if row['engine']=='study':
                    assert row['style']==style and row['presentationPacing']['mode']=='3s'
            copied={**g,'game':len(allgames)+1,'style':style}
            allgames.append(copied);games.append(copied)
        moves=[r for g in games for r in g['moveData']];own=[r for r in moves if r['engine']=='study']
        wins=sum(g['result']==('1-0' if g['studyColor']=='white' else '0-1') for g in games)
        draws=sum(g['result']=='1/2-1/2' for g in games)
        profiles.append({'style':style,'referenceTarget':1960,'wins':wins,'draws':draws,'losses':len(games)-wins-draws,
           'verifiedClockRows':len(moves),'aiActualTurn':dist([m['actualWallMs'] for m in own]),'aiCalculation':dist([m['actualSearchResponseMs'] for m in own]),
           'aiDisclosedPresentationWait':dist([m['presentationPacing']['actualWaitMs'] for m in own]),
           'games':[{'game':g['game'],'color':g['studyColor'],'result':g['result'],'termination':g['termination'],'plies':g['plies'],'wallTimeMs':g['wallTimeMs'],'finalClocksMs':g['finalClocksMs']} for g in games]})
    summary={'method':'Real 5+0 local disclosed AI matches, actual service clock accounting. Same nominal 1960 reference and fixed disclosed 3-second presentation preference. No accelerated clocks. Two games per strategy, alternate colors. Each strategy remains provisional, not a population Elo estimate.',
       'referenceEngine':reference_id,'profiles':profiles,'completedGames':len(allgames),'verifiedClockPlies':sum(x['verifiedClockRows'] for x in profiles)}
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/'matches.json').write_text(json.dumps({'games':allgames,'summary':summary},indent=2)+'\n')
    (args.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
