#!/bin/bash
cd "$(dirname "$0")" || exit 1
python3 late_return.py --login || exit 1
echo; echo "Checking each tool with one small call..."
python3 late_return.py --check || exit 1
echo; echo "Running the replays. This uses your plan limits."
if command -v caffeinate >/dev/null; then caffeinate -i python3 late_return.py "$@"; else python3 late_return.py "$@"; fi
