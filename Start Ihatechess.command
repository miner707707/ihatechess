#!/bin/bash
# Ihatechess - double-click to start (macOS)
# First start: installs everything it needs (a few minutes). Later starts: opens straight away.
# The very first time macOS may block it: right-click this file, choose Open, then Open again.

cd "$(dirname "$0")" || exit 1
VPY=".venv/bin/python"

find_python() {
  local c
  for c in python3.13 python3.12 python3.11 \
           /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 \
           /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 \
           /Library/Frameworks/Python.framework/Versions/3.11/bin/python3 \
           /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
    if command -v "$c" >/dev/null 2>&1 &&
       "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
      echo "$c"
      return 0
    fi
  done
  return 1
}

if [ "$(cat .venv/setup-ok 2>/dev/null)" != "$PWD" ] || [ ! -x "$VPY" ]; then
  rm -rf .venv  # first run, or the folder was moved
  echo
  echo "  Ihatechess - first-time setup"
  echo "  This downloads what the app needs. It takes a few minutes and only happens once."
  echo
  if ! PY="$(find_python)"; then
    osascript -e 'display dialog "Ihatechess needs Python (free). The download page opens now: install Python, then double-click Start Ihatechess again." buttons {"OK"} default button 1 with title "Ihatechess"' >/dev/null 2>&1
    open "https://www.python.org/downloads/macos/"
    exit 1
  fi
  echo "  Using Python: $PY"
  echo "  [1/3] Creating a private folder for the app's libraries..."
  "$PY" -m venv .venv &&
  echo "  [2/3] Downloading libraries (Qt, OpenCV, chess tools)..." &&
  "$VPY" -m pip install --upgrade pip --quiet --disable-pip-version-check &&
  "$VPY" -m pip install -r requirements.txt --quiet --disable-pip-version-check &&
  "$VPY" -m pip install -e . --no-deps --quiet --disable-pip-version-check &&
  echo "  [3/3] Checking the installation..." &&
  "$VPY" -c "import chessvision.ui.app" || {
    echo
    echo "  Setup did not finish. The most common reason is no internet connection."
    echo "  Check it, then double-click Start Ihatechess again."
    read -r -p "  Press Enter to close this window."
    exit 1
  }
  echo "$PWD" > .venv/setup-ok
  echo
  echo "  Done!"
fi

# Stockfish unzipped into this folder: let macOS run it (downloaded files are quarantined).
xattr -dr com.apple.quarantine stockfish* 2>/dev/null

nohup "$VPY" -m chessvision >/dev/null 2>&1 &
echo
echo "  Ihatechess is starting. You can close this window."
echo "  Tip: drag this file to the Dock to start it with one click next time."
sleep 3
