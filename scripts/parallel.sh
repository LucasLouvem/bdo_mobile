#!/usr/bin/env bash
# Roda scripts do npm ao mesmo tempo e mostra a saída só de quem falhar.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
logs=$(mktemp -d)
trap 'rm -rf "$logs"' EXIT
declare -A pids
for name in "$@"; do
  npm run --silent "$name" >"$logs/$name" 2>&1 & pids[$name]=$!
done
status=0
for name in "$@"; do
  if wait "${pids[$name]}"; then
    echo "ok     $name"
  else
    status=1
    echo "FALHOU $name"
    cat "$logs/$name"
  fi
done
exit "$status"
