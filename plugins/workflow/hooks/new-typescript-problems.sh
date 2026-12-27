#!/bin/sh
set -eu
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"
. "$hooks/changes.sh"
. "$hooks/problems.sh"

main() {
  commit=$1 left_out=$2
  shift 2
  make_work_folder
  list_changed_files > "$work/changed"
  copy_old_files "$commit" < "$work/changed"
  check_types "$(pwd -P)" "$@" || { explain_not_run TypeScript < "$work/errors"; exit 0; }
  cat "$work/errors" >&2
  jq -r '.leftOut[]' "$work/report" >> "$left_out"
  report_problems
}

list_changed_files() {
  git -c core.quotepath=off diff --name-only --no-renames "$commit"
  list_untracked
}

check_types() {
  root=$1
  shift
  node --no-warnings "$hooks/check_typescript.mjs" "$CLAUDE_PLUGIN_DATA/tools" "$root" "$work/old" "$work/changed" "$@" \
    > "$work/report" 2> "$work/errors"
}

report_problems() {
  read_problems current . > "$work/new.json"
  read_problems old "$work/old" > "$work/old.json"
  list_new_problems
}

read_problems() { jq ".$1" "$work/report" | describe_problems | add_code "$2"; }

main "$@"
