#!/bin/sh
standards=$(cd "$(dirname "$0")/../standards" && pwd)
python_tools=$CLAUDE_PLUGIN_DATA/tools/python/bin
node_tools=$CLAUDE_PLUGIN_DATA/tools/node_modules/.bin

main() {
  for file; do
    [ -f "$file" ] || continue
    check_file "$file" || exit 1
  done
}

check_file() {
  case $1 in
    *.py | *.pyi) check_python "$1" && find_comments "$1" ;;
    *.ts | *.tsx | *.mts | *.cts) check_typescript "$1" && find_comments "$1" ;;
    *.rs) find_comments "$1" ;;
    *.json) check_json "$1" ;;
  esac
}

check_python() {
  run "$python_tools/ruff" check --no-cache --quiet --config="$standards/python/ruff.toml" --output-format=concise "$1"
  run "$python_tools/flake8" --config="$standards/python/flake8.ini" "$1"
}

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

main "$@"
