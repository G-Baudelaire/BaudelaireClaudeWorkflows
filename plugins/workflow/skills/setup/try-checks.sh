#!/bin/sh
set -u
. "$(dirname "$0")/../../hooks/common.sh"

main() {
  cd "$(git rev-parse --show-toplevel)" || exit 1
  require_current_config || exit 1
  output=$(mktemp)
  trap 'rm -f "$output"' EXIT
  require_no_changes
  require_base_branch
  find_last_changes
  [ -z "${install_command:-}" ] || try_install
  try_checks
}

require_no_changes() {
  [ -n "$(git status --porcelain)" ] || return 0
  echo "Not tried: there are uncommitted changes."
  exit 1
}

require_base_branch() {
  head=$(git rev-parse HEAD)
  [ "$head" != "$(git rev-parse -q --verify "$base")" ] || return 0
  [ "$head" != "$(git rev-parse -q --verify "origin/$base")" ] || return 0
  echo "Not tried: $base is not checked out."
  exit 1
}

find_last_changes() {
  changed=$(git -c core.quotepath=off show -m --first-parent --name-only --format= --diff-filter=d HEAD)
  export changed
}

try_install() {
  worktree=$(mktemp -d "$private/worktree.XXXXXX") || exit 1
  trap 'remove_worktree; rm -f "$output"' EXIT
  trap 'exit 1' HUP INT TERM
  git worktree add -q --detach "$worktree" || exit 1
  echo "In a new worktree:"
  (cd "$worktree" || exit 1; check=$install_command; try_check; report_edits)
  remove_worktree
}

remove_worktree() {
  [ -d "$worktree" ] || return 0
  git worktree remove --force "$worktree" 2> /dev/null || rm -rf "$worktree"
  git worktree prune
}

try_checks() {
  printf '%s\n%s\n' "${quick_checks:-}" "${team_pipeline:-}" | awk 'NF && !seen[$0]++' | while IFS= read -r check; do
    try_check
    report_edits || break
  done
}

report_edits() {
  edited=$(git status --porcelain)
  [ -n "$edited" ] || return 0
  printf 'STOPPED: that command changed files:\n%s\n' "$edited"
  return 1
}

try_check() {
  start=$(date +%s)
  sh -c "$check" > "$output" 2>&1 < /dev/null
  case $? in
    0) result=PASSED ;;
    126 | 127) result="COULD NOT RUN" ;;
    *) result=FAILED ;;
  esac
  echo "$result in $(($(date +%s) - start))s: $check"
  [ "$result" = PASSED ] || tail -n 20 "$output" | sed 's/^/    /'
}

main
