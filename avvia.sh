#!/bin/bash
# Accende Jarvis su Mac e Linux (server, pagina, orecchio, Telegram e posta se configurati). Ctrl+C per spegnere.
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
if [ ! -x .venv/bin/python ]; then
  $PY -m venv .venv && .venv/bin/python -m pip install -q --upgrade pip && .venv/bin/python -m pip install -q -r requirements.txt
fi
exec .venv/bin/python avvia.py "$@"
