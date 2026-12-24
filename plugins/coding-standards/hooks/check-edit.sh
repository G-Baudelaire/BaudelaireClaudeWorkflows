#!/bin/sh
. "$(dirname "$0")/common.sh"
path=$(field .tool_input.file_path)
file=$(cd "$(dirname "$path")" && pwd -P)/$(basename "$path")
case $file in
  "$root"/*) file=${file#"$root"/} ;;
  *) exit 0 ;;
esac
git check-ignore -q "$file" && exit 0

if ! problems=$("$hooks/new-problems.sh" "$base" "$file" 2>&1); then
  jq -n --arg reason "$problems" '{systemMessage: "coding-standards checks skipped: \($reason)"}'
elif [ -n "$problems" ]; then
  printf 'Fix these new problems:\n%s\n' "$problems" >&2
  exit 2
fi
