#!/bin/sh
. "$(dirname "$0")/common.sh"
. "$hooks/changes.sh"
test_files='(^|/)(tests?|__tests__)/|(^|/)(test_[^/]*|[^/]*_test|conftest)\.py$|\.(test|spec)\.[cm]?tsx?$'
passed=$(git rev-parse --absolute-git-dir)/coding-standards-passed
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

write_tree() {
  objects=$(git rev-parse --path-format=absolute --git-path objects)
  mkdir "$work/objects"
  cp "$(git rev-parse --git-path index)" "$work/index" 2>/dev/null
  (
    export GIT_INDEX_FILE="$work/index" GIT_OBJECT_DIRECTORY="$work/objects" GIT_ALTERNATE_OBJECT_DIRECTORIES="$objects"
    git add -A 2>/dev/null && git write-tree 2>/dev/null
  ) || echo "unknown $(date +%s) $$"
}

describe_code() {
  echo "$commit"
  write_tree
  cat "$config"
}

check_rust() {
  for file in $(printf '%s\n' "$changed" | grep '\.rs$'); do
    manifest=$(cd "$(dirname "$file")" && cargo locate-project --workspace --message-format=plain 2>/dev/null) || continue
    dirname "$manifest"
  done | sort -u | while IFS= read -r folder; do
    folder=${folder#"$root"}
    folder=${folder#/}
    "$hooks/new-rust-problems.sh" "$commit" "${folder:-.}"
  done
}

check_python_types() {
  case ${checks:-} in *basedpyright*) return ;; esac
  files=$(printf '%s\n' "$changed" | grep -E '\.pyi?$') || return
  "$hooks/new-type-problems.sh" "$commit" $files
}

[ -n "$changed" ] || exit 0
code=$(describe_code | shasum)
[ "$code" != "$(cat "$passed" 2>/dev/null)" ] || exit 0

IFS='
'
set -f
"$hooks/new-problems.sh" "$base" $changed >> "$work/failed" 2>> "$work/skipped"
check_rust >> "$work/failed" 2>> "$work/skipped"
check_python_types >> "$work/failed" 2>> "$work/skipped"
"$hooks/new-security-problems.sh" "$commit" $changed > "$work/security" 2>> "$work/skipped"
cat "$work/failed" "$work/security" | wc -l > "$work/counts"
unset IFS
uncommitted=$(list_changed HEAD)
if [ -z "$uncommitted" ] || printf '%s\n' "$uncommitted" | grep -qvE "$test_files"; then
  run_team_checks "${checks:-}"
else
  code=
fi
cat "$work/security" >> "$work/failed"

if [ -s "$work/failed" ]; then
  failures=$(awk '{ total += $1 } END { print total }' "$work/counts")
  event=$(field .hook_event_name)
  if [ "$event" = PreToolUse ] || [ "$event" = Review ] || "$hooks/may-retry.sh" "$failures" "$(field .stop_hook_active)"; then
    { echo "Fix these first:"; cat "$work/failed"; } >&2
    exit 2
  fi
  jq -n --rawfile failed "$work/failed" '{continue: false, stopReason: "Paused: no progress on these checks. Take a look before continuing.\n\($failed)"}'
  exit 0
fi
if [ -s "$work/skipped" ]; then
  notice="Workflow checks skipped:
$(cat "$work/skipped")
"
else
  echo "$code" > "$passed"
fi
notice=${notice:-}$(list_silenced)
[ -z "$notice" ] || jq -n --arg notice "$notice" '{systemMessage: $notice}'
