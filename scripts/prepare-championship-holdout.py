#!/usr/bin/env python3
"""Prepare separate world-championship positions, never used for fitting."""
import argparse,importlib.util,json,re
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pgn-dir",type=Path,required=True);p.add_argument("--engine",type=Path,required=True)
    p.add_argument("--exclude",type=Path,required=True,help="Original training-corpus positions JSON")
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    spec=importlib.util.spec_from_file_location("prepare",Path(__file__).with_name("prepare-position-corpus.py"))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    seen={" ".join(r["fen"].split()[:4]) for r in json.loads(args.exclude.read_text())}
    positions=[];events=[]
    engine=mod.Engine(args.engine.resolve())
    try:
        for path in sorted(args.pgn_dir.glob("WorldChamp*.pgn")):
            games=re.split(r"(?=\[Event )",path.read_text(encoding="utf-8",errors="replace"))
            for game in games:
                if not game.strip():continue
                headers=dict(re.findall(r'\[(\w+) "([^"]*)"\]',game))
                if not {"WhiteElo","BlackElo","Round"}.issubset(headers):continue
                body=re.sub(r'\[[^\]]*\]','',game)
                body=re.sub(r'\{[^}]*\}',' ',body)
                while re.search(r'\([^()]*\)',body):body=re.sub(r'\([^()]*\)',' ',body)
                body=re.sub(r'\d+\.(?:\.\.)?',' ',body)
                body=re.sub(r'\$\d+',' ',body)
                tokens=[t for t in body.split() if t not in ("1-0","0-1","1/2-1/2","*")]
                last=min(len(tokens)-2,100)
                if last<24:continue
                targets={round(16+i*(last-16)/4) for i in range(5)}
                prefix=[];kept=[]
                for i in range(max(targets)+1):
                    fen,legal=engine.board(prefix)
                    if i in targets and legal:
                        key=" ".join(fen.split()[:4])
                        if key not in seen:
                            seen.add(key);kept.append({"ply":i,"fen":fen,"features":engine.features(),"legalCount":len(legal)})
                    if i<max(targets):prefix.append(mod.san_move(tokens[i],fen,legal))
                if kept:
                    gid=len(events)+1
                    events.append({"game":gid,"source":path.name,"round":headers["Round"],
                                   "whiteRating":int(headers["WhiteElo"]),"blackRating":int(headers["BlackElo"]),"positions":len(kept)})
                    positions.extend({"game":gid,"split":"test",**r} for r in kept)
    finally:engine.close()
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"positions.json").write_text(json.dumps(positions,separators=(",",":"))+"\n")
    source={"method":"Additional external holdout: five positions per World Championship game, no game or board overlap with training data used. No refitting or model selection.",
            "sourceUrl":"https://pgnmentor.com/files.html",
            "mirrors":[{"year":2016,"url":"https://github.com/rozim/ChessData/blob/master/PgnMentor/WorldChamp2016.pgn","sha":"4b201b642c442353bed0d7d0fdcda3a244f827f9"},
                       {"year":2018,"url":"https://github.com/rozim/ChessData/blob/master/PgnMentor/WorldChamp2018.pgn","sha":"ae567ed6d683e660ca644e27c6b0dd514a8b9066"},
                       {"year":2021,"url":"https://github.com/rozim/ChessData/blob/master/PgnMentor/WorldChamp2021.pgn","sha":"411a41827109a0372389938b86a7411a7c1089a3"}],
            "games":events,"positions":len(positions)}
    (args.out/"corpus.json").write_text(json.dumps(source,indent=2)+"\n")
    print("World Championship holdout:",len(events),"games,",len(positions),"positions")
if __name__=="__main__":main()
