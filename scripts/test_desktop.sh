#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run the template app on desktop (Xvfb) before building an APK: print what
# a phone would install, then open Home through main.py for a few seconds.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="$ROOT/p4a_app"
VENV_DIR="${VENV_DIR:-$ROOT/.venv-desktop}"
SECONDS_OPEN="${SECONDS_OPEN:-20}"

PYTHON="$VENV_DIR/bin/python3"
PIP="$VENV_DIR/bin/pip"

if [[ ! -x "$PYTHON" ]]; then
  python3 -m venv "$VENV_DIR"
  "$PIP" install -q -U pip
fi

"$PIP" install -q -U --pre omnipython-apps

echo "== main.py --plan: what a phone would install =="
"$PYTHON" "$APP/main.py" --plan

echo "== main.py: Home for ${SECONDS_OPEN} s =="
LOG="$(mktemp)"
trap 'rm -f "$LOG"' EXIT
RUN=("$PYTHON" "$APP/main.py")
if command -v xvfb-run >/dev/null 2>&1; then
  RUN=(xvfb-run -a "${RUN[@]}")
else
  echo "xvfb-run not found; using SDL_VIDEODRIVER=dummy"
  export SDL_VIDEODRIVER=dummy
fi
set +e
APPKIT_DATA="$(mktemp -d)" timeout "$SECONDS_OPEN" "${RUN[@]}" >"$LOG" 2>&1
code=$?
set -e
cat "$LOG"
# Home runs until it's closed, so the timeout ending it is the pass.
if [[ $code -ne 124 ]] || grep -q "Traceback" "$LOG"; then
  echo "Home didn't stay open (exit $code)" >&2
  exit 1
fi
echo "Home stayed open for ${SECONDS_OPEN} s"
