#!/bin/sh
set -eu
. "$(dirname "$0")/../../hooks/common.sh"
standards=$(cd "$(dirname "$0")/../../standards" && pwd)
settings=.claude/settings.local.json

main() {
  enter_main_checkout
  create_folders
  hide .claude.local/
  require_current_config || exit 1
  require_untracked_settings
  hide "$settings"
  update_settings
  echo "Updated $PWD/$settings"
}

enter_main_checkout() {
  git_folder=$(git rev-parse --path-format=absolute --git-common-dir)
  cd "$(dirname "$git_folder")"
}

create_folders() { mkdir -p .claude .claude.local "$git_folder/info"; }

hide() { git check-ignore -q "$1" || echo "/$1" >> "$git_folder/info/exclude"; }

require_untracked_settings() {
  git ls-files --error-unmatch "$settings" > /dev/null 2>&1 || return 0
  echo "Not changed: the team tracks $settings."
  exit 1
}

update_settings() {
  [ -s "$settings" ] || echo '{}' > "$settings"
  work=$(mktemp)
  trap 'rm -f "$work"' EXIT
  merge_settings > "$work"
  cat "$work" > "$settings"
}

merge_settings() {
  jq -s --arg checks "$(list_allowed_commands)" '
    def add_missing($rules): reduce $rules[] as $rule (. // []; if index([$rule]) then . else . + [$rule] end);
    def drop_merge_checks: map(select(endswith("/hooks/check-merge.sh\" *)") | not));
    .[0] as $old | .[1] as $new
    | $old * $new
    | .permissions.allow = ($old.permissions.allow // [] | drop_merge_checks | add_missing($new.permissions.allow + ($checks | split("\n") | map("Bash(\(.))"))))
    | .permissions.ask = ($old.permissions.ask | add_missing($new.permissions.ask))
  ' "$settings" "$standards/settings.json"
}

list_allowed_commands() {
  list_simple_checks
  printf 'sh "%s/hooks/check-merge.sh" *\n' "${standards%/standards}"
}

list_simple_checks() {
  printf '%s\n%s\n%s\n' "${quick_checks:-}" "${team_pipeline:-}" "${install_command:-}" | sed 's/ \$changed$/ :all/' | grep -vE '^$|[][$&|;<>()`*\\]' | sed 's/ :all$/ */'
}

main
