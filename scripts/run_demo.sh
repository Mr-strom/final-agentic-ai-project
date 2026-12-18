#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -x .venv/bin/python ]]; then
    exec .venv/bin/python scripts/run_demo.py
else
    exec .venv/Scripts/python.exe scripts/run_demo.py
fi
