#!/usr/bin/env python3
"""Import the documented public CC0 chess CSV sample; discard identity and timing fields."""
import argparse,csv,hashlib,json
from pathlib import Path
RANGES=((1,151),(2001,2200),(4001,4200),(6001,6200),(8001,8200),(10001,10200),(12001,12200),(14001,14200),(16001,16200),(18001,18200),(19801,20059))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    result={a:[] for a,b in RANGES}
    with args.csv.open(newline="",encoding="utf-8") as f:
        reader=csv.DictReader(f)
        for row in reader:
            line=reader.line_num
            bucket=next((a for a,b in RANGES if a<=line<=b),None)
            if bucket is None:continue
            try:
                result[bucket].append({"sourceRow":line,
                    "gameHash":hashlib.sha256(row["id"].encode()).hexdigest()[:20],
                    "rated":row["rated"].upper()=="TRUE","whiteRating":int(row["white_rating"]),
                    "blackRating":int(row["black_rating"]),"moves":row["moves"],"result":row["winner"]})
            except (ValueError,KeyError,TypeError):continue
    args.out.mkdir(parents=True,exist_ok=True)
    for a,records in result.items():
        (args.out/f"source-{a}.json").write_text(json.dumps(records))
    print("Imported",sum(map(len,result.values())),"anonymized game records")
if __name__=="__main__":main()
