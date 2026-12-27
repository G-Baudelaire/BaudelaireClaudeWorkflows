#!/bin/sh
set -eu
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"

main() {
  base=$1
  shift
  make_work_folder
  copy_old_versions "$@"
  "$hooks/lint.sh" "$@" > "$work/new.txt"
  (cd "$work/old" && "$hooks/lint.sh" "$@") > "$work/old.txt"
  remove_numbers old
  remove_numbers new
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

remove_numbers() {
  sed -E 's/([^A-Za-z0-9_])[0-9]+/\1/g' "$work/$1.txt" > "$work/$1.keys"
}

list_new_problems() {
  awk -v old="$work/old.keys" -v full="$work/new.txt" '
    FILENAME == old { known[$0]++; next }
    { getline line < full; if (known[$0]-- <= 0) print line }
  ' "$work/old.keys" "$work/new.keys"
}

main "$@"
