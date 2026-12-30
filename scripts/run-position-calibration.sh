#!/usr/bin/env bash
# Real-clock local disclosed AI baseline/candidate reference calibration.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
if [[ $# -lt 1 || $# -gt 3 ]]; then
  echo "Usage: $0 STOCKFISH [NEW_OUTPUT_FOLDER] [FIRST_PORT]" >&2; exit 2
fi
sf="$(realpath "$1")"
out="$(realpath -m "${2:-$root/data/position-calibration}")"
port="${3:-18891}"
[[ -x "$sf" && "$port" =~ ^[0-9]+$ ]] || { echo "Invalid executable or port" >&2; exit 2; }
((port>=1024 && port<=65530)) || { echo "Invalid port range" >&2; exit 2; }
[[ ! -e "$out" ]] || { echo "Output already exists, choose a new folder" >&2; exit 2; }
cd "$root"
[[ -x build/sirco-cheap-steak && -x build/sirco-position-candidate ]] || { echo "Run make and make position-candidate first" >&2; exit 2; }
mkdir -p "$out"
pids=()
cleanup(){ for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
variants=(candidate candidate candidate candidate baseline baseline)
ratings=(1960 2200 2400 2600 2200 2600)
for i in 0 1 2 3 4 5; do
  p=$((port+i))
  binary="$root/build/sirco-cheap-steak"
  [[ "${variants[$i]}" != candidate ]] || binary="$root/build/sirco-position-candidate"
  PORT="$p" ENGINE_BIN="$binary" STATE_FILE="$out/server-$p.json" node src/service/server.mjs > "$out/server-$p.log" 2>&1 &
  pids+=("$!")
done
for i in 0 1 2 3 4 5; do
  p=$((port+i));ready=0
  for attempt in {1..20}; do
    if grep -q '^Sirco disclosed-bot service:' "$out/server-$p.log" && curl -fsS "http://127.0.0.1:$p/v1/health" >/dev/null 2>&1; then ready=1;break;fi
    sleep 0.25
  done
  ((ready)) || { echo "Server $p unavailable" >&2; exit 1; }
done
games=()
for i in 0 1 2 3 4 5; do
  for color in white black; do
    name="${variants[$i]}-${ratings[$i]}-$color"
    node scripts/paced-service-benchmark.mjs "$((port+i))" cheap-steak "${ratings[$i]}" "$color" 3s "$sf" "$out/$name.json" balanced > "$out/$name.log" 2>&1 &
    games+=("$!");pids+=("$!")
  done
done
failed=0
for pid in "${games[@]}"; do wait "$pid" || failed=1; done
((failed==0)) || { echo "At least one match incomplete; inspect logs" >&2; exit 1; }
python3 scripts/summarize-position-calibration.py --runs "$out" --out "$out/aggregate"
