#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
if [ ! -f .venv/.airlink-ready ]; then
  .venv/bin/python -m pip install --no-cache-dir -r requirements.txt
  touch .venv/.airlink-ready
fi
exec .venv/bin/python desktop/app.py
