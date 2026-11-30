#!/bin/sh
set -eu

if [ "$#" -ne 2 ] || [ -z "$1" ] || [ -z "$2" ]; then
    printf 'Usage: %s <pinned-companion-checkout> <new-output-root>\n' "$0" >&2
    exit 2
fi

study=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
if [ ! -f "$study/run_sustained.py" ]; then
    study="$study/scripts/research/mujoco-dropout-braking"
fi

python=${PYTHON:-python3.12}
repo=$1
output=$2

mkdir -- "$output"
PYTHON="$python" sh "$study/reproduce.sh" "$repo" "$output/baseline"

mkdir -- "$output/sustained" "$output/staged" "$output/guarded"
"$python" -B "$study/run_sustained.py" --phase mechanism --repo="$repo" \
    --baseline-audit="$output/baseline/robustness-audit.json" --out="$output/sustained/mechanism"
"$python" -B "$study/audit_sustained.py" --run="$output/sustained/mechanism" > "$output/sustained/mechanism-audit.json"

for round in sustained staged guarded; do
    directory="$output/$round"
    "$python" -B "$study/run_$round.py" --phase matrix --repo="$repo" --out="$directory/matrix"
    "$python" -B "$study/audit_$round.py" --run="$directory/matrix" > "$directory/matrix-audit.json"
    "$python" -B "$study/select_$round.py" --matrix-audit="$directory/matrix-audit.json" --out="$directory/selection.json"
    "$python" -B "$study/run_$round.py" --phase holdout --repo="$repo" \
        --selection="$directory/selection.json" --out="$directory/holdout"
    "$python" -B "$study/audit_$round.py" --run="$directory/holdout" > "$directory/holdout-audit.json"
done

printf 'Evidence, selections and audits saved in %s\n' "$output"
