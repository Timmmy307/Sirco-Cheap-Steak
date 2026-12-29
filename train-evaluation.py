#!/usr/bin/env python3
"""Fit a bounded static evaluation correction from verified completed-game labels.
Requires NumPy for offline fitting only. No human identity or timing data is used.
"""
import argparse,json,subprocess
from pathlib import Path
import numpy as np

def load_features(binary,analysis,match):
    p=subprocess.Popen([str(binary)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
    def ask(cmd,prefix):
        p.stdin.write(cmd+'\n');p.stdin.flush()
        for line in p.stdout:
            if line.startswith(prefix):return line.strip()
        raise RuntimeError('Engine disconnected')
    samples=[]
    try:
        games={g['game']:g for g in match['games']}
        for review in analysis['games']:
            game=games[review['game']]
            moves=game['moves']
            if moves!=[r['move'] for r in review['moves']]:raise ValueError('Analysis moves mismatch')
            for i,r in enumerate(review['moves']):
                score=r['beforeSideToMove']
                if score['kind']!='cp' or abs(score['value'])>1000:continue
                prefix='position startpos'+(' moves '+' '.join(moves[:i]) if i else '')
                line=ask(prefix+'\nfeatures','info string features ')
                x=[float(v) for v in line.split()[3:]]
                if len(x)!=10:raise ValueError('Unexpected features')
                samples.append((game['game'],x,score['value']/100))
    finally:
        p.stdin.write('quit\n');p.stdin.flush();p.wait(timeout=5)
    return samples

def predict(X,w):return X[:,0]+np.clip(X@w,-3,3)
def stats(X,y,w):
    err=predict(X,w)-y
    return {'positions':len(y),'maeCp':float(np.mean(np.abs(err))*100),'rmseCp':float(np.sqrt(np.mean(err**2))*100)}
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--engine',type=Path,required=True);a.add_argument('--match',type=Path,required=True);a.add_argument('--analysis',type=Path,required=True)
    a.add_argument('--header',type=Path,required=True);a.add_argument('--report',type=Path,required=True)
    args=a.parse_args()
    match=json.loads(args.match.read_text());analysis=json.loads(args.analysis.read_text())
    rows=load_features(args.engine.resolve(),analysis,match)
    games=np.array([r[0] for r in rows]);X=np.array([r[1] for r in rows]);y=np.array([r[2] for r in rows])
    # Whole games are separated before fitting. No held-out result is used to tune coefficients.
    test=games%4==0;valid=games%4==3;train=~(test|valid)
    if min(np.sum(test),np.sum(valid),np.sum(train))<20:raise ValueError('Insufficient separate data')
    scale=np.maximum(np.sqrt(np.mean(X[train]**2,axis=0)),.1)
    Z=X[train]/scale; residual=y[train]-X[train,0]
    zero=np.zeros(X.shape[1]); candidates=[]
    for ridge in [1,3,10,30,100,300]:
        coeff=np.linalg.solve(Z.T@Z+ridge*np.eye(Z.shape[1]),Z.T@residual)/scale
        candidates.append((stats(X[valid],y[valid],coeff)['maeCp'],ridge,coeff))
    _,ridge,w=min(candidates,key=lambda x:x[0])
    report={'method':'Ridge regression against reference centipawn scores; correction bounded to 300 CP; separate whole-game train, validation and test splits. Only finite CP positions within ±1000 included.',
            'trainingGames':sorted(set(map(int,games[train]))),'validationGames':sorted(set(map(int,games[valid]))),'testGames':sorted(set(map(int,games[test]))),'ridge':ridge,'weights':w.tolist(),
            'baseline':{k:stats(X[v],y[v],zero) for k,v in [('train',train),('validation',valid),('test',test)]},
            'candidate':{k:stats(X[v],y[v],w) for k,v in [('train',train),('validation',valid),('test',test)]},
            'limitation':'Static prediction improvement does not prove playing-strength improvement. Games share initial positions and one reference engine; candidate is not deployed without a real-clock comparison.'}
    args.header.write_text('#pragma once\n#include <array>\nconstexpr std::array<double,10> LEARNED_CORRECTION={'+','.join(f'{v:.12g}' for v in w)+'};\n')
    args.report.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
