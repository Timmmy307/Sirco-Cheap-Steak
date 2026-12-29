#!/usr/bin/env bash
# Run eight local disclosed-AI games with genuine 5+0 clocks.
# Usage: bash scripts/run-rating-reference.sh /path/to/stockfish [new-output-folder] [first-port]
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
if [[ $# -lt 1 || $# -gt 3 ]]; then
  echo "Usage: $0 STOCKFISH [NEW_OUTPUT_FOLDER] [FIRST_PORT]" >&2; exit 2
fi
sf="$(realpath "$1")"
out="$(realpath -m "${2:-$root/data/rating-reference}")"
port="${3:-18871}"
[[ -x "$sf" && "$port" =~ ^[0-9]+$ ]] || { echo "Invalid Stockfish executable or port" >&2; exit 2; }
(( port >= 1024 && port <= 65532 )) || { echo "Invalid first port" >&2; exit 2; }
[[ ! -e "$out" ]] || { echo "Output folder already exists; choose a new one" >&2; exit 2; }
mkdir -p "$out"
cd "$root"
pids=()
cleanup() {
  for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
for i in 0 1 2 3; do
  p=$((port+i))
  PORT="$p" STATE_FILE="$out/server-$p.json" node src/service/server.mjs > "$out/server-$p.log" 2>&1 &
  pids+=("$!")
done
for i in 0 1 2 3; do
  p=$((port+i))
  ready=0
  for attempt in {1..20}; do
    if grep -q '^Sirco disclosed-bot service:' "$out/server-$p.log" &&
       curl -fsS "http://127.0.0.1:$p/v1/health" >/dev/null 2>&1; then ready=1; break; fi
    sleep 0.25
  done
  ((ready)) || { echo "Server $p did not become ready" >&2; exit 1; }
done
games=()
ratings=(1320 1448 2200 2600)
profiles=(cheap-steak-novice cheap-steak-club cheap-steak cheap-steak)
for i in 0 1 2 3; do
  for color in white black; do
    name="${ratings[$i]}-$color"
    node scripts/paced-service-benchmark.mjs "$((port+i))" "${profiles[$i]}" "${ratings[$i]}" "$color" 3s "$sf" "$out/$name.json" balanced > "$out/$name.log" 2>&1 &
    games+=("$!")
    pids+=("$!")
  done
done
failed=0
for pid in "${games[@]}"; do wait "$pid" || failed=1; done
((failed==0)) || { echo "At least one match failed; inspect logs in $out" >&2; exit 1; }
python3 scripts/summarize-ratings.py --runs "$out" --out "$out/aggregate"
