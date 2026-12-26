#!/bin/sh
set -u
tools=$CLAUDE_PLUGIN_DATA/tools
export OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY="$CLAUDE_PLUGIN_DATA/vulnerabilities"
commit=$1
shift
work=$(cd "$(mktemp -d)" && pwd -P) || exit 1
trap 'rm -rf "$work"' EXIT

copy_versions() {
  mkdir -p "$work/old/$(dirname "$1")" "$work/new/$(dirname "$1")"
  git show "$commit:$1" > "$work/old/$1" 2>/dev/null || rm "$work/old/$1"
  if [ -f "$1" ]; then cp "$1" "$work/new/$1"; fi
}

find_secrets() {
  "$tools/gitleaks" dir . --no-banner --redact --exit-code 0 --report-format json --report-path - 2>/dev/null > "$work/report" ||
    { echo "gitleaks could not run" >&2; return; }
  jq -r '.[] | "\(.File): Remove this secret: \(.RuleID)"' "$work/report" | sort
}

find_vulnerabilities() {
  set -- --recursive --no-resolve --offline-vulnerabilities --download-offline-databases --format json
  [ ! -f osv-scanner.toml ] || set -- "$@" --config osv-scanner.toml
  "$tools/osv-scanner" scan source "$@" . 2>/dev/null > "$work/report" || case $? in
    1) ;;
    128) return ;;
    *) echo "osv-scanner could not run" >&2; return ;;
  esac
  jq -r --arg folder "$(pwd -P)/" '.results[] | (.source.path | ltrimstr($folder)) as $file | .packages[]
    | "\($file): Vulnerable dependency: \(.package.name) \(.groups[].ids[0])"' "$work/report" | sort
}

for file in "$@" .gitleaks.toml .gitleaksignore osv-scanner.toml; do copy_versions "$file"; done
for find in find_secrets find_vulnerabilities; do
  (cd "$work/new" && $find) > "$work/new.txt"
  [ -s "$work/new.txt" ] || continue
  (cd "$work/old" && $find) > "$work/old.txt"
  comm -13 "$work/old.txt" "$work/new.txt"
done
