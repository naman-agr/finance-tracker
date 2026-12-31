#!/bin/bash
# Double-click to open the app. The first time, it also installs what the app needs.
cd "$(dirname "$0")" || exit 1
url="http://localhost:8765"

# Already running? Just show it.
if curl -s -m 2 "$url/_stcore/health" >/dev/null; then
  open "$url"
  exit 0
fi

if [[ ! -x .venv/bin/python ]]; then
  for candidate in python3 python3.13 python3.12 python3.11 \
      ~/miniconda3/bin/python3 ~/anaconda3/bin/python3 ~/opt/anaconda3/bin/python3 ~/miniforge3/bin/python3 \
      /opt/anaconda3/bin/python3 /opt/miniconda3/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
    if "$candidate" -c 'import sys, venv, ensurepip; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
      python="$candidate"
      break
    fi
  done
  if [[ -z "$python" ]]; then
    echo "This needs Python 3.10 or newer. Install it from https://www.python.org/downloads/ and try again."
    exit 1
  fi
  echo "Setting up for the first time. This takes a minute or two..."
  "$python" -m venv .venv || exit 1
fi

# Install packages the first time, and again whenever requirements.txt changes.
if ! cmp -s requirements.txt .venv/installed.txt; then
  .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt || {
    echo "Couldn't install the packages. Check your internet connection and try again."
    exit 1
  }
  cp requirements.txt .venv/installed.txt
fi

echo "Finance Tracker is open in your browser. Close this window to quit it."
exec .venv/bin/python -m streamlit run app.py
