#!/bin/bash
# Rebuild the eight demo casts in ../demo from the raw recordings in ../raw:
# builders -> built/ -> retime.py (one continuous 4 Dec run). Needs uv (uvx) for pyte.
set -euo pipefail
cd "$(dirname "$0")"
PY=(uvx --quiet --with pyte python)
mkdir -p built analysis
"${PY[@]}" build_demo.py > analysis/logs-build_demo.txt
"${PY[@]}" build_stage6.py > analysis/logs-build_stage6.txt
"${PY[@]}" build_live.py > analysis/logs-build_live.txt
"${PY[@]}" retime.py | tee analysis/logs-retime.txt
