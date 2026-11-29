#!/bin/bash
# Ihatechess - start script for Linux (X11). First run installs everything.
cd "$(dirname "$0")" || exit 1
VPY=".venv/bin/python"
if [ "$(cat .venv/setup-ok 2>/dev/null)" != "$PWD" ] || [ ! -x "$VPY" ]; then
  rm -rf .venv  # first run, or the folder was moved
  PY=""
  for c in python3.13 python3.12 python3.11 python3; do
    if command -v "$c" >/dev/null 2>&1 &&
       "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
      PY="$c"; break
    fi
  done
  [ -n "$PY" ] || { echo "Please install Python 3.11+ (and python3-venv) with your package manager."; exit 1; }
  echo "First-time setup (a few minutes)..."
  "$PY" -m venv .venv && "$VPY" -m pip install -q --upgrade pip && "$VPY" -m pip install -q -r requirements.txt &&
    "$VPY" -m pip install -q -e . --no-deps &&
    "$VPY" -c "import chessvision.ui.app" || { echo "Setup failed; check your internet connection."; exit 1; }
  echo "$PWD" > .venv/setup-ok
fi
nohup "$VPY" -m chessvision >/dev/null 2>&1 &
