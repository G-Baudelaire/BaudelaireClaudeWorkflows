#!/bin/sh
. "$(dirname "$0")/common.sh"
test_files='(^|/)(tests?|__tests__)/|(^|/)(test_[^/]*|[^/]*_test|conftest)\.py$|\.(test|spec)\.[cm]?tsx?$'
linter_settings='(^|/)(\.?(clippy|ruff|rustfmt)\.toml|\.flake8|\.gitleaks(\.toml|ignore)|\.?mypy\.ini|osv-scanner\.toml|\.?pylintrc|pyrightconfig\.json|biome\.jsonc?|\.oxlintrc\.jsonc?|\.(eslint|prettier)(rc[^/]*|ignore)|(eslint|prettier)\.config\.[^/]*|tsconfig[^/]*\.json|\.pre-commit-config\.yaml)$'
passed=$(git rev-parse --absolute-git-dir)/coding-standards-passed
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

list_changed() {
  git -c core.quotepath=off diff --name-only --diff-filter=d "$1"
  git -c core.quotepath=off ls-files --others --exclude-standard
}

describe_code() {
  git rev-parse HEAD
  git diff HEAD
  git ls-files --others --exclude-standard -z | xargs -0 shasum
  cat "$config"
}

check_rust() {
  for file in $(printf '%s\n' "$changed" | grep '\.rs$'); do
    manifest=$(cd "$(dirname "$file")" && cargo locate-project --workspace --message-format=plain 2>/dev/null) || continue
    dirname "$manifest"
  done | sort -u | while IFS= read -r folder; do
    folder=${folder#"$root"}
    folder=${folder#/}
    "$hooks/new-rust-problems.sh" "$commit" "${folder:-.}"
  done
}

check_python_types() {
  case ${checks:-} in *basedpyright*) return ;; esac
  files=$(printf '%s\n' "$changed" | grep -E '\.pyi?$') || return
  "$hooks/new-type-problems.sh" "$commit" $files
}

find_new_suppressions() {
  for file in $(printf '%s\n' "$changed" | grep -E '\.(pyi?|rs|[cm]?tsx?)$'); do
    git show "$commit:$file" 2>/dev/null | list_suppressions > "$work/old"
    list_suppressions < "$file" | comm -13 "$work/old" - | sed "s|^|$file: |"
  done
}

commit=$(git merge-base "origin/$base" HEAD 2>/dev/null || git merge-base "$base" HEAD 2>/dev/null)
changed=$(list_changed "${commit:-HEAD}")
export changed
code=$(describe_code | shasum)
if [ -z "$changed" ] || [ "$code" = "$(cat "$passed" 2>/dev/null)" ]; then exit 0; fi

IFS='
'
set -f
"$hooks/new-problems.sh" "$base" $changed >> "$work/failed" 2>> "$work/skipped"
check_rust >> "$work/failed" 2>> "$work/skipped"
check_python_types >> "$work/failed" 2>> "$work/skipped"
"$hooks/new-security-problems.sh" "$commit" $changed > "$work/security" 2>> "$work/skipped"
suppressed=$(find_new_suppressions)
cat "$work/failed" "$work/security" | wc -l > "$work/counts"
unset IFS
uncommitted=$(list_changed HEAD)
if [ -z "$uncommitted" ] || printf '%s\n' "$uncommitted" | grep -qvE "$test_files"; then run_team_checks "${checks:-}"; fi
cat "$work/security" >> "$work/failed"

if [ -s "$work/failed" ]; then
  failures=$(awk '{ total += $1 } END { print total }' "$work/counts")
  if [ "$(field .hook_event_name)" = PreToolUse ] || "$hooks/may-retry.sh" "$failures" "$(field .stop_hook_active)"; then
    { echo "Fix these first:"; cat "$work/failed"; } >&2
    exit 2
  fi
  jq -n --rawfile failed "$work/failed" '{continue: false, stopReason: "Paused: no progress on these checks. Take a look before continuing.\n\($failed)"}'
  exit 0
fi
if [ -s "$work/skipped" ]; then
  notice="coding-standards checks skipped:
$(cat "$work/skipped")
"
else
  echo "$code" > "$passed"
fi
[ -z "$suppressed" ] || notice="${notice:-}New suppressions on this branch:
$suppressed
"
settings=$(printf '%s\n' "$changed" | grep -E "$linter_settings")
[ -z "$settings" ] || notice="${notice:-}Linter settings changed on this branch:
$settings"
[ -z "${notice:-}" ] || jq -n --arg notice "$notice" '{systemMessage: $notice}'
