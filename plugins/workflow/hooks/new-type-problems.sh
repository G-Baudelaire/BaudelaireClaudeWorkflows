#!/bin/sh
set -eu
hooks=$(cd "$(dirname "$0")" && pwd)
standards=$(cd "$hooks/../standards" && pwd)
. "$hooks/common.sh"

main() {
  commit=$1
  shift
  find_checker || exit 0
  find_packages || exit 0
  make_work_folder
  check_types "$(pwd -P)" "$@" > "$work/new.json"
  [ "$(cat "$work/new.json")" != "[]" ] || exit 0
  check_old_types "$@" > "$work/old.json"
  list_new_problems
}

find_checker() {
  checker=$CLAUDE_PLUGIN_DATA/tools/node_modules/.bin/basedpyright
  "$checker" --version > /dev/null 2>&1 || { echo "basedpyright could not run" >&2; return 1; }
}

find_packages() {
  python=$(find_python)
  [ -n "$python" ] || { echo "basedpyright needs a .venv with the project's packages" >&2; return 1; }
}

find_python() {
  for folder in .venv venv; do
    [ ! -x "$folder/bin/python" ] || { echo "$(pwd -P)/$folder/bin/python"; return; }
  done
}

check_types() {
  read_lines "$@" > "$work/lines.json"
  write_checker_config "$@" > "$work/config.json"
  "$checker" --project "$work/config.json" --pythonpath "$python" --outputjson 2>/dev/null > "$work/report" || [ $? = 1 ] ||
    { echo "basedpyright could not run" >&2; exit 1; }
  list_problems "$1/"
}

read_lines() {
  folder=$1
  shift
  for file; do jq -Rn --arg file "$file" '{($file): [inputs]}' < "$folder/$file"; done | jq -s add
}

write_checker_config() {
  jq -n --arg root "$1" --arg standard "$standards/python/basedpyright.json" \
    '{extends: $standard, include: ($ARGS.positional | .[1:] | map("\($root)/\(.)")), executionEnvironments: [{root: $root, extraPaths: ["\($root)/src"]}]}' \
    --args "$@"
}

list_problems() {
  jq --arg folder "$1" --slurpfile lines "$work/lines.json" '[.generalDiagnostics[] | select(.severity == "error" or .severity == "warning")
    | {line: (.range.start.line + 1), text: "\(.message | split("\n")[0]) (\(.rule // "syntax"))", file: (.file | ltrimstr($folder))}
    | . + {code: $lines[0][.file][.line - 1]}]' "$work/report"
}

check_old_types() {
  mkdir "$work/old"
  git archive "$commit" | tar -x -C "$work/old"
  for file; do
    shift
    [ ! -f "$work/old/$file" ] || set -- "$@" "$file"
  done
  if [ $# = 0 ]; then echo "[]"; else check_types "$work/old" "$@"; fi
}

list_new_problems() {
  jq -r --slurpfile old "$work/old.json" '
    def key: "\(.file): \(.text)";
    ($old[0] | group_by(key) | map({key: (.[0] | key), value: length}) | from_entries) as $known
    | group_by(key) | map(sort_by(. as $new | any($old[0][]; key == ($new | key) and .code == $new.code) | not) | .[($known[.[0] | key] // 0):][]) | sort_by(.file, .line)[]
    | "\(.file):\(.line): \(.text)"' "$work/new.json"
}

main "$@"
