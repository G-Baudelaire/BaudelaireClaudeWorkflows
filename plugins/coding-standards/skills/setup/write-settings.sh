#!/bin/sh
set -eu
standards=$(cd "$(dirname "$0")/../../standards" && pwd)
folder=$(git rev-parse --path-format=absolute --git-common-dir)
. "$folder/coding-standards.sh"
cd "$(dirname "$folder")"
settings=.claude/settings.local.json
if git ls-files --error-unmatch "$settings" > /dev/null 2>&1; then
  echo "Not changed: the team tracks $settings."
  exit 1
fi

list_simple_checks() {
  printf '%s\n%s\n' "${checks:-}" "${push_checks:-}" | sed 's/ \$changed$/ :all/' | grep -vE '^$|[][$&|;<>()`*\\]' | sed 's/ :all$/ */'
}

mkdir -p .claude "$folder/info"
git check-ignore -q "$settings" || echo "/$settings" >> "$folder/info/exclude"
[ -s "$settings" ] || echo '{}' > "$settings"
work=$(mktemp)
trap 'rm -f "$work"' EXIT
jq -s --arg checks "$(list_simple_checks)" '
  .[0] as $old | .[1] as $new
  | ($old.permissions.allow // []) as $allowed
  | ($new.permissions.allow + ($checks | split("\n") | map("Bash(\(.))"))) as $wanted
  | $old * $new
  | .permissions.allow = reduce ($allowed + $wanted)[] as $rule ([]; if index([$rule]) then . else . + [$rule] end)
' "$settings" "$standards/settings.json" > "$work"
cat "$work" > "$settings"
echo "Updated $PWD/$settings"
