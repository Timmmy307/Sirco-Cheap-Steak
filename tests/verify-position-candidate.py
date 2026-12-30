#!/usr/bin/env python3
"""Validate compiled learned evaluator against held-out positions and disabled styles."""
import argparse,json,math,statistics,subprocess
from pathlib import Path
import numpy as np

class UCI:
    def __init__(self,path):
        self.proc=subprocess.Popen([str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=1,text=True)
        self.ask("uci","uciok");self.ask("isready","readyok")
    def ask(self,cmd,prefix):
        self.proc.stdin.write(cmd+"\n");self.proc.stdin.flush()
        for line in self.proc.stdout:
            if line.startswith(prefix):return line.strip()
        raise RuntimeError("Engine closed unexpectedly")
    def set_style(self,style):
        self.proc.stdin.write("setoption name Style value "+style+"\n");self.proc.stdin.flush()
        self.ask("isready","readyok")
    def eval(self,fen):
        return int(self.ask("position fen "+fen+"\nevaluate","info string evaluation cp ").split()[-1])
    def close(self):
        self.proc.stdin.write("quit\n");self.proc.stdin.flush();self.proc.wait(timeout=10)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--labeled",type=Path,required=True)
    p.add_argument("--training",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    training=json.loads(args.training.read_text())
    weights=np.array(training["candidateWeights"])
    rows=[r for r in json.loads(args.labeled.read_text())["rows"] if r["split"]=="test" and r["referenceScore"]["kind"]=="cp" and abs(r["referenceScore"]["value"])<=1000]
    baseline=UCI(args.baseline.resolve());candidate=UCI(args.candidate.resolve())
    results=[];max_inference_error=0;style_matches=0
    try:
        for row in rows:
            base=baseline.eval(row["fen"]);actual=candidate.eval(row["fen"])
            assert abs(base-row["features"][0]*100)<=0.01
            expected=base+100*float(np.clip(np.dot(row["features"],weights),-2.5,2.5))
            err=abs(actual-expected)
            assert err<=1.01,("Candidate inference mismatch",err)
            max_inference_error=max(max_inference_error,err)
            results.append({"game":row["game"],"ply":row["ply"],"baseCp":base,"candidateCp":actual,"referenceCp":row["referenceScore"]["value"]})
        for style in ("Activity","Structure","KingSafety","Endgame"):
            baseline.set_style(style);candidate.set_style(style)
            for row in rows[::30]:
                assert baseline.eval(row["fen"])==candidate.eval(row["fen"]),style
                style_matches+=1
    finally:
        baseline.close();candidate.close()
    def stats(key):
        err=[r[key]-r["referenceCp"] for r in results]
        return {"maeCp":round(statistics.mean(abs(e) for e in err),3),
                "rmseCp":round(math.sqrt(statistics.mean(e*e for e in err)),3)}
    output={"method":"Compiled candidate and baseline evaluations on the fixed held-out set, including unchanged alternative strategies","testPositions":len(results),
            "maxInferenceDifferenceCp":round(max_inference_error,4),"alternateStyleChecks":style_matches,
            "baseline":stats("baseCp"),"candidate":stats("candidateCp"),"passed":True,"rows":results}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(output,indent=2)+"\n")
    print(json.dumps({k:v for k,v in output.items() if k!="rows"}))
if __name__=="__main__":main()
