#!/bin/sh
set -eu
hooks=$(cd "$(dirname "$0")" && pwd)
base=$1
shift
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/old"

commit=$(git merge-base "origin/$base" HEAD 2>/dev/null || git merge-base "$base" HEAD)
for file; do
  git cat-file -e "$commit:$file" 2>/dev/null || continue
  mkdir -p "$work/old/$(dirname "$file")"
  git show "$commit:$file" > "$work/old/$file"
done

"$hooks/lint.sh" "$@" > "$work/new.txt"
(cd "$work/old" && "$hooks/lint.sh" "$@") > "$work/old.txt"
for side in old new; do
  sed -E 's/([^A-Za-z0-9_])[0-9]+/\1/g' "$work/$side.txt" > "$work/$side.keys"
done
awk -v old="$work/old.keys" -v full="$work/new.txt" '
  FILENAME == old { known[$0]++; next }
  { getline line < full; if (known[$0]-- <= 0) print line }
' "$work/old.keys" "$work/new.keys"
