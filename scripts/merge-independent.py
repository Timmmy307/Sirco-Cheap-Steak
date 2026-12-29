#!/usr/bin/env python3
"""Merge separate independent Stockfish reviews, verifying correspondence with match records."""
import json, importlib.util
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'benchmarks'/'pacing'
load=lambda p:json.loads((root/p).read_text())
raw=load('matches.json')['games']
low=load('low-analysis.json')
high=load('high-strength/unrestricted-independent-analysis.json')
assert low['method']==high['method']
reviews=low['games']+[{**g,'game':len(low['games'])+i} for i,g in enumerate(high['games'],1)]
assert len(reviews)==len(raw)
for game,review in zip(raw,reviews):
    assert game['game']==review['game'] and game['moves']==[r['move'] for r in review['moves']]
rows=[r for g in reviews for r in g['moves']]
assert len(rows)==low['independentLegalityCheck']['verifiedPlies']+high['independentLegalityCheck']['verifiedPlies']
spec=importlib.util.spec_from_file_location('analysis',Path(__file__).with_name('analyze-moves.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
out={'method':low['method'],'independentLegalityCheck':{'verifiedPlies':len(rows),'method':low['independentLegalityCheck']['method']},
     'limitations':low['limitations'],'games':reviews,'study':m.metrics([r for r in rows if r['engine']=='study']),'stockfish':m.metrics([r for r in rows if r['engine']=='stockfish'])}
(root/'analysis.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({'totalVerifiedMoves':len(rows),'study':out['study'],'stockfish':out['stockfish']},indent=2))
