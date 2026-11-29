#!/bin/sh
set -eu

if [ "$#" -ne 2 ] || [ -z "$1" ] || [ -z "$2" ]; then
    printf 'Usage: %s <pinned-companion-checkout> <new-output-root>\n' "$0" >&2
    exit 2
fi

study=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
python=${PYTHON:-python3.12}
repo=$1
output=$2

"$python" -B -c '
import sys

if sys.version_info[:2] != (3, 12):
    sys.exit("Use Python 3.12 or point PYTHON to a Python 3.12 interpreter.")

import mujoco
import numpy

if (mujoco.__version__, numpy.__version__) != ("3.3.7", "2.2.6"):
    sys.exit("Install mujoco==3.3.7 and numpy==2.2.6 in this environment.")
'

mkdir -- "$output"
"$python" -B "$study/run.py" --repo "$repo" --out="$output/dropout"
"$python" -B "$study/audit.py" --repo "$repo" --run="$output/dropout" > "$output/dropout-audit.json"
"$python" -B "$study/run_robustness.py" --repo "$repo" --out="$output/robustness"
"$python" -B "$study/audit_robustness.py" --run="$output/robustness" > "$output/robustness-audit.json"

printf 'Evidence and audits saved in %s\n' "$output"
