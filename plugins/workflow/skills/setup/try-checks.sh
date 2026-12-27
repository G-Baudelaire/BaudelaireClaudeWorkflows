#!/bin/sh
set -u

main() {
  cd "$(git rev-parse --show-toplevel)" || exit 1
  load_config
  output=$(mktemp)
  trap 'rm -f "$output"' EXIT
  require_no_changes
  require_base_branch
  find_last_changes
  try_checks
}

load_config() {
  . "$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.claude.local/checks.sh"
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

try_checks() {
  printf '%s\n%s\n' "${checks:-}" "${push_checks:-}" | awk 'NF && !seen[$0]++' | while IFS= read -r check; do
    try_check
    edited=$(git status --porcelain)
    [ -z "$edited" ] || { printf 'STOPPED: that command changed files:\n%s\n' "$edited"; break; }
  done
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
