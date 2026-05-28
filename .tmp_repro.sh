#!/usr/bin/env bash
set -euo pipefail
SKIP_COMPILE_JSON='["bridge.py"]'
mapfile -t skip_args < <(echo "$SKIP_COMPILE_JSON" | jq -r '.[]')
echo "count=${#skip_args[@]}"
for s in "${skip_args[@]}"; do
  printf '[%s] len=%d hex=' "$s" "${#s}"
  printf '%s' "$s" | od -An -tx1 | tr -d ' \n'
  echo
done
echo "calling python check..."
python .github/scripts/cython_compile.py \
  --module Bridge \
  --source-dir Parashell-Modules/Source/Bridge \
  --output-dir build/repro \
  --skip-compile "${skip_args[@]}"
