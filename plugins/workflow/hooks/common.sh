checks_are_on() { [ "${CODING_STANDARDS:-on}" != off ]; }

read_event() { input=$(cat); }

read_field() { printf '%s' "$input" | jq -r "$1 // empty"; }

is_pushing() { [ "$(read_field .hook_event_name)" = PreToolUse ]; }

enter_event_folder() { cd "$(read_field .cwd)"; }

load_config() {
  git_folder=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || return
  private=$(dirname "$git_folder")/.claude.local
  config=$private/checks.sh
  [ -f "$config" ] || return
  unset base checks push_checks quick_checks team_pipeline install_command
  config_error=$(sh -n "$config" 2>&1) || return 0
  . "$config"
  return 0
}

require_current_config() {
  load_config || { echo "There is no .claude.local/checks.sh" >&2; return 1; }
  [ -z "$config_error" ] || { echo "$config_error" >&2; return 1; }
  ! uses_old_names || { explain_old_names >&2; return 1; }
}

uses_old_names() {
  [ -n "${checks+set}${push_checks+set}" ] || grep -qE '^ *(push_)?checks=' "$config"
}

explain_old_names() {
  echo "$config uses the old names checks or push_checks. To rename them to quick_checks and team_pipeline, run /workflow:setup"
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

find_python() {
  for folder in .venv venv; do
    [ ! -x "$folder/bin/python" ] || { echo "$(pwd -P)/$folder/bin/python"; return; }
  done
}

explain_not_run() {
  colours=$(printf '\033')'\[[0-9;]*m'
  reason=$(sed "s/$colours//g" | awk '
    tolower($0) ~ /error|fatal|failed|not found|no such/ { print; found = 1; exit }
    NF { last = $0 }
    END { if (!found) print last }')
  echo "$1 could not run${reason:+: $reason}" >&2
}

count_skipped_as_failed() { cat "$work/skipped" >> "$work/failed"; }

find_similar() {
  tools=$CLAUDE_PLUGIN_DATA/tools
  "$tools/python/bin/python" -I "$hooks/find_similar.py" "$tools" "$private/functions.db" "$@" 2> "$work/similar" ||
    explain_failure "$(tail -n 1 "$work/similar")"
}

explain_failure() {
  case $1 in
    sqlite3.DatabaseError*) advice="Delete $private/functions.db, and the next run rebuilds it." ;;
    *) advice="If the model is missing, run /workflow:setup. It does not work on Intel Macs." ;;
  esac
  printf 'Similar functions: could not run. %s\n%s\n' "$1" "$advice"
}
