#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
if command -v uv >/dev/null; then
  test -x .venv/bin/python || uv venv --python 3.12
  uv pip install -r requirements.txt
else
  test -x .venv/bin/python || python3 -m venv .venv
  .venv/bin/python -m pip install -r requirements.txt
fi
exec .venv/bin/python -m uvicorn apps.api.main:app --host 127.0.0.1 --port "${PORT:-8080}" --no-access-log
