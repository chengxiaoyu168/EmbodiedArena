#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export DYLD_FALLBACK_LIBRARY_PATH="/Library/Frameworks/Python.framework/Versions/3.14/lib:${DYLD_FALLBACK_LIBRARY_PATH:-/usr/local/lib:/usr/lib}"
if [[ ! -f subtensor.wasm ]]; then
  curl -fLsS --retry 2 https://github.com/opentensor/subtensor/releases/download/v501/subtensor.wasm -o subtensor.wasm.part
  mv subtensor.wasm.part subtensor.wasm
fi
if [[ ! -d node_modules/@acala-network/chopsticks-core ]]; then
  npm ci --ignore-scripts --no-audit --no-fund
fi
mkdir -p ../runs/dev-home
export HOME="$PWD/../runs/dev-home"
node local.mjs "$@" | grep --line-buffered '^EA |'
