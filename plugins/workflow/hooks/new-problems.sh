#!/bin/sh
set -eu
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"
. "$hooks/problems.sh"

main() {
  base=$1
  shift
  make_work_folder
  copy_old_versions "$@"
  "$hooks/lint.sh" "$@" > "$work/new.txt"
  (cd "$work/old" && "$hooks/lint.sh" "$@") > "$work/old.txt"
  read_problems "$work/old" < "$work/old.txt" > "$work/old.json"
  read_problems . < "$work/new.txt" > "$work/new.json"
  list_new_problems
}

copy_old_versions() {
  mkdir "$work/old"
  commit=$(git merge-base "origin/$base" HEAD 2>/dev/null || git merge-base "$base" HEAD)
  for file; do
    git cat-file -e "$commit:$file" 2>/dev/null || continue
    mkdir -p "$work/old/$(dirname "$file")"
    git show "$commit:$file" > "$work/old/$file"
  done
}

read_problems() {
  jq -Rn '[inputs | capture("^(?<file>.*?):(?<line>[0-9]+):") as $place
    | {file: $place.file, line: ($place.line | tonumber), key: gsub("(?<before>[^A-Za-z0-9_])[0-9]+"; .before), shown: .}]' | add_code "$1"
}

main "$@"
