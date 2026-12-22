#!/usr/bin/env bash
set -eu
PLUGIN="$(cd "$(dirname "$0")/../../../.." && pwd)"
cp -R "$PLUGIN/tests/samples/nextjs/." .
rm -f expected.txt functions.txt
git init -q .
python3 -B "$PLUGIN/engine/function_map.py" . --start > /dev/null
python3 "$(dirname "$0")/edit_by_hand.py" "$PLUGIN/tests/samples/nextjs/functions.txt"
