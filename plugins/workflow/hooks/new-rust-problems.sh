#!/bin/sh
set -eu
hooks=$(cd "$(dirname "$0")" && pwd)
standards=$(cd "$hooks/../standards" && pwd)
. "$hooks/common.sh"
. "$hooks/problems.sh"

main() {
  commit=$1
  workspace=$2
  find_cache
  make_work_folder
  find_problems "$workspace" > "$work/new"
  [ -s "$work/new" ] || exit 0
  if [ ! -f "$cache/problems" ]; then save_old_problems; fi
  comm -13 "$cache/problems" "$work/new"
}

find_cache() {
  version=$(cat "$0" "$standards/rust/clippy.toml" | shasum | cut -c1-12)
  cache=$(git rev-parse --absolute-git-dir)/coding-standards-clippy/$version/$commit/$workspace
}

find_problems() {
  run_clippy "$1"
  list_problems | sort -u | cut -f1 | sed 's|^\./||' | sort
}

run_clippy() {
  (cd "$1" && CLIPPY_CONF_DIR="$standards/rust" cargo clippy --quiet --workspace --all-targets --message-format=json -- \
    --cap-lints=warn -A clippy::all -W clippy::too_many_lines -W clippy::excessive_nesting) > "$work/output" 2> "$work/errors" ||
    { explain_not_run "cargo clippy in $workspace" < "$work/errors"; exit 1; }
}

list_problems() {
  jq -r --arg folder "$workspace" 'select(.reason == "compiler-message") | .message
    | select(.code.code == "clippy::too_many_lines" or .code.code == "clippy::excessive_nesting")
    | .spans[0] as $span | ($span.text[0].text | capture("(?<name>fn \\w+)").name // ltrimstr(" ")) as $code
    | "\($folder)/\($span.file_name | ltrimstr("./")): \(.message | sub("\\([0-9]+/(?<limit>[0-9]+)\\)"; "(limit \(.limit))")): \($code)\t\($span.line_start)"' "$work/output"
}

save_old_problems() {
  mkdir -p "$cache"
  copy_old_code "$commit"
  if [ -f "$work/old/$workspace/Cargo.toml" ]; then
    CARGO_TARGET_DIR=$work/target find_problems "$work/old/$workspace" > "$work/problems"
  fi
  touch "$work/problems"
  mv "$work/problems" "$cache/problems"
}

main "$@"
