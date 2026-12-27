#!/usr/bin/env bash
set -euo pipefail

cd /Users/elizen/具身X

/opt/homebrew/bin/python3 tracker.py update --max-workers 6

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

/opt/homebrew/bin/python3 tracker.py export-public \
  --site-dir site \
  --out-dir "$TMP_DIR/pub" \
  --pro-dir "$TMP_DIR/pro"

/opt/homebrew/bin/python3 tracker.py publish-kv \
  --data-dir "$TMP_DIR/pub/data" \
  --pro-dir "$TMP_DIR/pro" \
  --endpoint https://robotics.elizen.me/data/_sync
