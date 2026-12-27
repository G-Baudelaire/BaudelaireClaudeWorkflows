#!/bin/sh
set -u
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"

main() {
  tools=$CLAUDE_PLUGIN_DATA/tools
  export OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY="$CLAUDE_PLUGIN_DATA/vulnerabilities"
  commit=$1
  shift
  make_work_folder || exit 1
  for file in "$@" .gitleaks.toml .gitleaksignore osv-scanner.toml; do copy_versions "$file"; done
  list_new_problems find_secrets
  list_new_problems find_vulnerabilities
}

copy_versions() {
  mkdir -p "$work/old/$(dirname "$1")" "$work/new/$(dirname "$1")"
  git show "$commit:$1" > "$work/old/$1" 2>/dev/null || rm "$work/old/$1"
  if [ -f "$1" ]; then cp "$1" "$work/new/$1"; fi
}

list_new_problems() {
  (cd "$work/new" && "$1") > "$work/new.txt"
  [ -s "$work/new.txt" ] || return 0
  (cd "$work/old" && "$1") > "$work/old.txt"
  comm -13 "$work/old.txt" "$work/new.txt"
}

find_secrets() {
  "$tools/gitleaks" dir . --no-banner --redact --exit-code 0 --report-format json --report-path - 2> "$work/errors" > "$work/report" ||
    { explain_not_run gitleaks < "$work/errors"; return; }
  jq -r '.[] | "\(.File): Remove this secret: \(.RuleID)"' "$work/report" | sort
}

find_vulnerabilities() {
  set -- --recursive --no-resolve --offline-vulnerabilities --download-offline-databases --format json
  [ ! -f osv-scanner.toml ] || set -- "$@" --config osv-scanner.toml
  "$tools/osv-scanner" scan source "$@" . 2> "$work/errors" > "$work/report" || case $? in
    1) ;;
    128) return ;;
    *) explain_not_run osv-scanner < "$work/errors"; return ;;
  esac
  jq -r --arg folder "$(pwd -P)/" '.results[] | (.source.path | ltrimstr($folder)) as $file | .packages[]
    | "\($file): Vulnerable dependency: \(.package.name) \(.groups[].ids[0])"' "$work/report" | sort
}

main "$@"
