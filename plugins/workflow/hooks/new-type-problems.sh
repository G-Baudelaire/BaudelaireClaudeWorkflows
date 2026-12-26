#!/bin/sh
set -eu
standards=$(cd "$(dirname "$0")/../standards" && pwd)
checker=$CLAUDE_PLUGIN_DATA/tools/node_modules/.bin/basedpyright
commit=$1
shift
work=$(cd "$(mktemp -d)" && pwd -P)
trap 'rm -rf "$work"' EXIT

find_python() {
  for folder in .venv venv; do
    [ ! -x "$folder/bin/python" ] || { echo "$(pwd -P)/$folder/bin/python"; return; }
  done
}

read_lines() {
  folder=$1
  shift
  for file; do jq -Rn --arg file "$file" '{($file): [inputs]}' < "$folder/$file"; done | jq -s add
}

check_types() {
  read_lines "$@" > "$work/lines.json"
  jq -n --arg root "$1" --arg standard "$standards/python/basedpyright.json" \
    '{extends: $standard, include: ($ARGS.positional | .[1:] | map("\($root)/\(.)")), executionEnvironments: [{root: $root, extraPaths: ["\($root)/src"]}]}' \
    --args "$@" > "$work/config.json"
  "$checker" --project "$work/config.json" --pythonpath "$python" --outputjson 2>/dev/null > "$work/report" || [ $? = 1 ] ||
    { echo "basedpyright could not run" >&2; exit 1; }
  jq --arg folder "$1/" --slurpfile lines "$work/lines.json" '[.generalDiagnostics[] | select(.severity == "error" or .severity == "warning")
    | {line: (.range.start.line + 1), text: "\(.message | split("\n")[0]) (\(.rule // "syntax"))", file: (.file | ltrimstr($folder))}
    | . + {code: $lines[0][.file][.line - 1]}]' "$work/report"
}

"$checker" --version > /dev/null 2>&1 || { echo "basedpyright could not run" >&2; exit 0; }
python=$(find_python)
[ -n "$python" ] || { echo "basedpyright needs a .venv with the project's packages" >&2; exit 0; }
check_types "$(pwd -P)" "$@" > "$work/new.json"
[ "$(cat "$work/new.json")" != "[]" ] || exit 0

mkdir "$work/old"
git archive "$commit" | tar -x -C "$work/old"
for file; do
  shift
  [ ! -f "$work/old/$file" ] || set -- "$@" "$file"
done
echo "[]" > "$work/old.json"
[ $# = 0 ] || check_types "$work/old" "$@" > "$work/old.json"
jq -r --slurpfile old "$work/old.json" '
  def key: "\(.file): \(.text)";
  ($old[0] | group_by(key) | map({key: (.[0] | key), value: length}) | from_entries) as $known
  | group_by(key) | map(sort_by(. as $new | any($old[0][]; key == ($new | key) and .code == $new.code) | not) | .[($known[.[0] | key] // 0):][]) | sort_by(.file, .line)[]
  | "\(.file):\(.line): \(.text)"' "$work/new.json"
