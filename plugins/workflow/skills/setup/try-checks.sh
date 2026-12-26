#!/bin/sh
set -u
cd "$(git rev-parse --show-toplevel)" || exit 1
. "$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.claude.local/checks.sh"
output=$(mktemp)
trap 'rm -f "$output"' EXIT

head=$(git rev-parse HEAD)
if [ -n "$(git status --porcelain)" ]; then
  echo "Not tried: there are uncommitted changes."
  exit 1
fi
if [ "$head" != "$(git rev-parse -q --verify "$base")" ] && [ "$head" != "$(git rev-parse -q --verify "origin/$base")" ]; then
  echo "Not tried: $base is not checked out."
  exit 1
fi

changed=$(git -c core.quotepath=off show -m --first-parent --name-only --format= --diff-filter=d HEAD)
export changed
printf '%s\n%s\n' "${checks:-}" "${push_checks:-}" | awk 'NF && !seen[$0]++' | while IFS= read -r check; do
  start=$(date +%s)
  sh -c "$check" > "$output" 2>&1 < /dev/null
  case $? in
    0) result=PASSED ;;
    126 | 127) result="COULD NOT RUN" ;;
    *) result=FAILED ;;
  esac
  echo "$result in $(($(date +%s) - start))s: $check"
  [ "$result" = PASSED ] || tail -n 20 "$output" | sed 's/^/    /'
  edited=$(git status --porcelain)
  [ -z "$edited" ] || { printf 'STOPPED: that command changed files:\n%s\n' "$edited"; break; }
done
