#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
dir=${1:-runs}
mkdir -p "$dir"
for n in 42 43 44 45 46; do
  python3 -m sim.learning "$n" "$dir"
done
python3 -m sim.stress "$dir"
python3 -m sim.reconcile "$dir"
python3 run_demo.py --output "$dir" --ablate "${@:2}"
for n in 43 44 45 46; do
  python3 run_demo.py --seed "$n" --tasks crossing --output "$dir"
done
python3 -m tools.check_evidence "$dir"
