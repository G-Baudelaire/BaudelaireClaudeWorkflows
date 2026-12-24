#!/bin/sh
set -eu
standards=$(cd "$(dirname "$0")/../standards" && pwd)
mkdir -p "$1"
cp "$standards/tools/package.json" "$1"
npm install --prefix "$1" --no-audit --no-fund --silent
uv venv -q --clear --python 3.14 "$1/python"
uv pip install -q --python "$1/python" -r "$standards/tools/requirements.txt"
"$1/python/bin/uncomment" --version
