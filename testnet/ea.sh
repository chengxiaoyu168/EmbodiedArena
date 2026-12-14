#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export PATH="$PWD/.venv-testnet/bin:$PATH"
if [[ -d /Library/Frameworks/Python.framework/Versions/3.14/lib ]]; then
  export DYLD_FALLBACK_LIBRARY_PATH="/Library/Frameworks/Python.framework/Versions/3.14/lib:${DYLD_FALLBACK_LIBRARY_PATH:-/usr/local/lib:/usr/lib}"
fi
if [[ -f /etc/ssl/cert.pem ]]; then export SSL_CERT_FILE=/etc/ssl/cert.pem; fi
command -v node >/dev/null || { echo 'Node.js required'; exit 1; }
py="$PWD/.venv-testnet/bin/python"
cli="$PWD/.venv-testnet/bin/btcli"
wallets="$HOME/.bittensor/wallets"
mode=${1:-help}
shift || true
case "$mode" in
  demo) exec "$py" testnet/nodes.py "$@" ;;
  prepare)
    [[ -t 0 && -t 1 ]] || { echo 'Use a private interactive terminal'; exit 1; }
    [[ -f "$wallets/ea-test/coldkeypub.txt" && -f "$wallets/ea-test/hotkeys/arena-owner" ]] || { echo 'Missing ea-test / arena-owner'; exit 1; }
    echo 'Private terminal only. Save each mnemonic offline. Never share output.'
    for name in arena-miner arena-validator; do
      file="$wallets/ea-test/hotkeys/$name"
      if [[ -e "$file" || -e "${file}pub.txt" ]]; then
        [[ -f "$file" ]] || { echo "Only public file exists: $name. Stop."; exit 1; }
        echo "Already present: $name"
      else
        "$cli" wallet new-hotkey --wallet-name ea-test --wallet-path "$wallets" --hotkey "$name" --use-password
        [[ -f "$file" ]] || exit 1
      fi
    done ;;
  weights) exec "$py" testnet/weights712.py "$@" ;;
  audit) exec "$py" testnet/connect.py --audit "${1:?receipt path required}" ;;
  status) exec "$py" testnet/connect.py "$@" ;;
  watch) exec "$py" testnet/connect.py --watch "$@" ;;
  standby) exec "$py" testnet/connect.py --watch --run --register ;;
  join|run)
    args=(--run)
    if [[ "$mode" == join ]]; then args+=(--register); fi
    if [[ $# == 1 ]]; then args+=(--netuid "$1"); elif [[ $# != 0 ]]; then exit 2; fi
    exec "$py" testnet/connect.py "${args[@]}" ;;
  *) echo 'bash testnet/ea.sh demo [--live] | prepare | status | watch | standby | join [NETUID] | run [NETUID] | audit RECEIPT'; exit 2 ;;
esac
