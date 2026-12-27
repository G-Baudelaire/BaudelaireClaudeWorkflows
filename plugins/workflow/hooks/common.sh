checks_are_on() { [ "${CODING_STANDARDS:-on}" != off ]; }

read_event() { input=$(cat); }

read_field() { printf '%s' "$input" | jq -r "$1 // empty"; }

enter_event_folder() { cd "$(read_field .cwd)"; }

load_config() {
  git_folder=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || return
  private=$(dirname "$git_folder")/.claude.local
  config=$private/checks.sh
  [ -f "$config" ] || return
  . "$config"
  return 0
}

enter_repo() {
  root=$(git rev-parse --show-toplevel)
  cd "$root"
}

make_work_folder() {
  work=$(mktemp -d) || return
  trap 'rm -rf "$work"' EXIT
  work=$(cd "$work" && pwd -P)
}

run_team_checks() {
  printf '%s\n' "$1" | grep . | while IFS= read -r check; do
    output=$(sh -c "$check" 2>&1 < /dev/null) && continue
    case $? in
      126 | 127) echo "$check could not run" >> "$work/skipped" ;;
      *) record_failure ;;
    esac
  done
}

find_similar() {
  tools=$CLAUDE_PLUGIN_DATA/tools
  "$tools/python/bin/python" -I "$hooks/find_similar.py" "$tools" "$private/functions.db" "$@" 2> "$work/similar" ||
    explain_failure "$(tail -n 1 "$work/similar")"
}

record_failure() {
  printf '%s failed:\n%s\n' "$check" "$(printf '%s' "$output" | tail -n 60)" >> "$work/failed"
  printf '%s\n' "$output" | count_failures >> "$work/counts"
}

count_failures() {
  grep -oiE '[0-9]+ (failed|failures?|errors?|problems?)' | awk '{ total += $1 } END { print total ? total : 1 }'
}

explain_failure() {
  case $1 in
    sqlite3.DatabaseError*) advice="Delete $private/functions.db, and the next run rebuilds it." ;;
    *) advice="If the model is missing, run /workflow:setup. It does not work on Intel Macs." ;;
  esac
  printf 'Similar functions: could not run. %s\n%s\n' "$1" "$advice"
}
