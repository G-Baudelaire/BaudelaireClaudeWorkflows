#!/bin/sh
standards=$(cd "$(dirname "$0")/../standards" && pwd)
python_tools=$CLAUDE_PLUGIN_DATA/tools/python/bin
node_tools=$CLAUDE_PLUGIN_DATA/tools/node_modules/.bin

run() {
  output=$("$@" 2>/dev/null) && return
  printf '%s\n' "$output" | grep -E ':[0-9]+:[0-9]+:' || fail "$1"
}

fail() {
  echo "$(basename "$1") could not run" >&2
  exit 1
}

find_comments() {
  output=$("$python_tools/uncomment" scan --config="$standards/uncomment.toml" "$1" 2>/dev/null) || fail uncomment
  printf '%s' "$output" | jq -r 'select(.verdict == "remove" or .reason == "keep_marker")
    | "\(.path):\(.line): Remove this comment: \(.text | split("\n")[0])"'
}

check_python() {
  run "$python_tools/ruff" check --no-cache --quiet --config="$standards/python/ruff.toml" --output-format=concise "$1"
  run "$python_tools/flake8" --config="$standards/python/flake8.ini" "$1"
}

check_typescript() {
  run "$node_tools/oxlint" --config="$standards/typescript/oxlintrc.json" --format=unix "$1"
}

check_json() {
  "$node_tools/biome" format --config-path="$standards/json" "$1" >/dev/null 2>&1
  case $? in
    0) ;;
    1) echo "$1:1: Put every key and list item on its own line, indented by 2 spaces" ;;
    *) fail biome ;;
  esac
}

for file; do
  [ -f "$file" ] || continue
  case $file in
    *.py | *.pyi) check_python "$file" && find_comments "$file" ;;
    *.ts | *.tsx | *.mts | *.cts) check_typescript "$file" && find_comments "$file" ;;
    *.rs) find_comments "$file" ;;
    *.json) check_json "$file" ;;
  esac || exit 1
done
