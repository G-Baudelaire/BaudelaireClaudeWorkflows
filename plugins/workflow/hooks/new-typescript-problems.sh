#!/bin/sh
set -eu
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"
. "$hooks/problems.sh"

main() {
  commit=$1
  shift
  make_work_folder
  check_types "$(pwd -P)" "$@" > "$work/new.json" || exit 0
  [ "$(cat "$work/new.json")" != "[]" ] || exit 0
  check_old_types "$@" > "$work/old.json"
  list_new_problems
}

check_types() {
  node "$hooks/check_typescript.mjs" "$CLAUDE_PLUGIN_DATA/tools" "$@" 2> "$work/errors" > "$work/report" ||
    { echo "TypeScript could not run" >&2; return 1; }
  cat "$work/errors" >&2
  describe_problems < "$work/report" | add_code "$1"
}

check_old_types() {
  copy_old_code "$commit"
  link_packages
  check_types "$work/old" "$@" 2> /dev/null
}

link_packages() {
  find . -name .git -prune -o -name node_modules -prune -print | while IFS= read -r folder; do
    [ ! -d "$work/old/$(dirname "$folder")" ] || ln -s "$PWD/$folder" "$work/old/$folder"
  done
}

main "$@"
