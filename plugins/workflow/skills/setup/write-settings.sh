#!/bin/sh
set -eu
standards=$(cd "$(dirname "$0")/../../standards" && pwd)
folder=$(git rev-parse --path-format=absolute --git-common-dir)
cd "$(dirname "$folder")"

hide() { git check-ignore -q "$1" || echo "/$1" >> "$folder/info/exclude"; }

mkdir -p .claude .claude.local "$folder/info"
hide .claude.local/
. ./.claude.local/checks.sh
settings=.claude/settings.local.json
if git ls-files --error-unmatch "$settings" > /dev/null 2>&1; then
  echo "Not changed: the team tracks $settings."
  exit 1
fi

list_simple_checks() {
  printf '%s\n%s\n' "${checks:-}" "${push_checks:-}" | sed 's/ \$changed$/ :all/' | grep -vE '^$|[][$&|;<>()`*\\]' | sed 's/ :all$/ */'
}

hide "$settings"
[ -s "$settings" ] || echo '{}' > "$settings"
work=$(mktemp)
trap 'rm -f "$work"' EXIT
jq -s --arg checks "$(list_simple_checks)" '
  def add_missing($rules): reduce $rules[] as $rule (. // []; if index([$rule]) then . else . + [$rule] end);
  .[0] as $old | .[1] as $new
  | $old * $new
  | .permissions.allow = ($old.permissions.allow | add_missing($new.permissions.allow + ($checks | split("\n") | map("Bash(\(.))"))))
  | .permissions.ask = ($old.permissions.ask | add_missing($new.permissions.ask))
' "$settings" "$standards/settings.json" > "$work"
cat "$work" > "$settings"
echo "Updated $PWD/$settings"
