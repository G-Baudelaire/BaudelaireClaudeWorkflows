#!/bin/sh
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"
. "$hooks/changes.sh"

main() {
  checks_are_on || exit 0
  read_event
  enter_event_folder && load_config && enter_repo || exit 0
  find_changes
  [ -n "$changed" ] || exit 0
  make_work_folder || exit 1
  ! already_passed || exit 0
  run_my_checks
  run_quick_checks
  if [ -s "$work/failed" ]; then report_failures; else report_success; fi
}

already_passed() {
  passed=$(git rev-parse --absolute-git-dir)/coding-standards-passed
  code=$(describe_code | shasum)
  [ "$code" = "$(cat "$passed" 2>/dev/null)" ]
}

describe_code() {
  echo "$commit"
  write_tree
  cat "$config"
}

write_tree() {
  objects=$(git rev-parse --path-format=absolute --git-path objects)
  mkdir "$work/objects"
  cp "$(git rev-parse --git-path index)" "$work/index" 2>/dev/null
  (
    export GIT_INDEX_FILE="$work/index" GIT_OBJECT_DIRECTORY="$work/objects" GIT_ALTERNATE_OBJECT_DIRECTORIES="$objects"
    git add -A 2>/dev/null && git write-tree 2>/dev/null
  ) || echo "unknown $(date +%s) $$"
}

run_my_checks() {
  IFS='
'
  set -f
  check_code >> "$work/failed" 2>> "$work/skipped"
  "$hooks/new-security-problems.sh" "$commit" $changed >> "$work/failed" 2>> "$work/skipped"
  wc -l < "$work/failed" > "$work/counts"
  unset IFS
}

check_code() {
  "$hooks/new-problems.sh" "$base" $changed
  check_rust
  check_python_types
  check_typescript_types
}

check_rust() {
  list_rust_workspaces | while IFS= read -r folder; do
    folder=${folder#"$root"}
    folder=${folder#/}
    "$hooks/new-rust-problems.sh" "$commit" "${folder:-.}"
  done
}

list_rust_workspaces() {
  for file in $(printf '%s\n' "$changed" | grep '\.rs$'); do
    manifest=$(cd "$(dirname "$file")" && cargo locate-project --workspace --message-format=plain 2>/dev/null) || continue
    dirname "$manifest"
  done | sort -u
}

check_python_types() {
  files=$(printf '%s\n' "$changed" | grep -E '\.pyi?$') || return
  "$hooks/new-type-problems.sh" "$commit" $files
}

check_typescript_types() {
  files=$(printf '%s\n' "$changed" | grep -E '\.[cm]?tsx?$') || return
  "$hooks/new-typescript-problems.sh" "$commit" $files
}

run_quick_checks() {
  if only_tests_are_uncommitted; then code=; else run_team_checks "${checks:-}"; fi
}

only_tests_are_uncommitted() {
  test_files='(^|/)(tests?|__tests__)/|(^|/)(test_[^/]*|[^/]*_test|conftest)\.py$|\.(test|spec)\.[cm]?tsx?$'
  uncommitted=$(list_changed HEAD)
  [ -n "$uncommitted" ] && ! printf '%s\n' "$uncommitted" | grep -qvE "$test_files"
}

report_failures() {
  if may_continue; then
    { echo "Fix these first:"; cat "$work/failed"; } >&2
    exit 2
  fi
  jq -n --rawfile failed "$work/failed" '{continue: false, stopReason: "Paused: no progress on these checks. Take a look before continuing.\n\($failed)"}'
  exit 0
}

may_continue() {
  failures=$(awk '{ total += $1 } END { print total }' "$work/counts")
  event=$(read_field .hook_event_name)
  [ "$event" = PreToolUse ] || [ "$event" = Review ] || "$hooks/may-retry.sh" "$failures" "$(read_field .stop_hook_active)"
}

report_success() {
  if [ -s "$work/skipped" ]; then
    notice="Workflow checks skipped:
$(cat "$work/skipped")
"
  else
    echo "$code" > "$passed"
  fi
  notice=${notice:-}$(list_silenced)
  [ -z "$notice" ] || jq -n --arg notice "$notice" '{systemMessage: $notice}'
}

main
