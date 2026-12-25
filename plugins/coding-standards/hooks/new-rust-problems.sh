#!/bin/sh
set -eu
standards=$(cd "$(dirname "$0")/../standards" && pwd)
commit=$1
workspace=$2
cache=$(git rev-parse --absolute-git-dir)/coding-standards-clippy/$commit/$workspace
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

run_clippy() {
  (cd "$1" && CLIPPY_CONF_DIR="$standards/rust" cargo clippy --quiet --workspace --all-targets --message-format=json -- \
    --cap-lints=warn -A clippy::all -W clippy::too_many_lines -W clippy::excessive_nesting) > "$work/output" 2>/dev/null ||
    { echo "cargo clippy could not run in $workspace" >&2; exit 1; }
  jq -r --arg folder "$workspace" 'select(.reason == "compiler-message") | .message
    | select(.code.code == "clippy::too_many_lines" or .code.code == "clippy::excessive_nesting")
    | .spans[0] as $span | ($span.text[0].text | capture("(?<name>fn \\w+)").name // ltrimstr(" ")) as $code
    | "\($folder)/\($span.file_name): \(.message | sub(" \\(.*"; "")): \($code)\t\($span.line_start)"' "$work/output" |
    sort -u | cut -f1 | sort
}

run_clippy "$workspace" > "$work/new"
[ -s "$work/new" ] || exit 0
if [ ! -f "$cache/problems" ]; then
  mkdir -p "$cache" "$work/old"
  git archive "$commit" | tar -x -C "$work/old"
  if [ -f "$work/old/$workspace/Cargo.toml" ]; then
    CARGO_TARGET_DIR=$work/target run_clippy "$work/old/$workspace" > "$work/problems"
  fi
  touch "$work/problems"
  mv "$work/problems" "$cache/problems"
fi
comm -13 "$cache/problems" "$work/new"
