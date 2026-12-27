[ "${CODING_STANDARDS:-on}" = off ] && [ "$(basename "$0")" != load-rules.sh ] && exit 0
hooks=$(cd "$(dirname "$0")" && pwd)
input=$(cat)
field() { printf '%s' "$input" | jq -r "$1 // empty"; }

count_failures() {
  grep -oiE '[0-9]+ (failed|failures?|errors?|problems?)' | awk '{ total += $1 } END { print total ? total : 1 }'
}

run_team_checks() {
  printf '%s\n' "$1" | grep . | while IFS= read -r check; do
    output=$(sh -c "$check" 2>&1 < /dev/null) && continue
    case $? in
      126 | 127) echo "$check could not run" >> "$work/skipped" ;;
      *)
        printf '%s failed:\n%s\n' "$check" "$(printf '%s' "$output" | tail -n 60)" >> "$work/failed"
        printf '%s\n' "$output" | count_failures >> "$work/counts"
        ;;
    esac
  done
}

find_similar() {
  tools=$CLAUDE_PLUGIN_DATA/tools
  "$tools/python/bin/python" -I "$hooks/find_similar.py" "$tools" "$private/functions.db" "$@" 2> "$work/similar" ||
    echo "Similar functions: could not run. Try /workflow:setup. $(tail -n 1 "$work/similar")"
}

cd "$(field .cwd)" || exit 0
git_folder=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || exit 0
private=$(dirname "$git_folder")/.claude.local
config=$private/checks.sh
[ -f "$config" ] || exit 0
. "$config"
root=$(git rev-parse --show-toplevel)
cd "$root" || exit 0
