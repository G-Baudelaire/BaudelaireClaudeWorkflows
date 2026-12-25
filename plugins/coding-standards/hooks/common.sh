[ "${CODING_STANDARDS:-on}" = off ] && exit 0
hooks=$(cd "$(dirname "$0")" && pwd)
input=$(cat)
suppressions='gitleaks:allow|# *(flake8: *noqa|fmt: *(off|skip)|mypy:|noqa|nosec|pragma: *no *cover|pylint: *(disable|skip-file)|pyright:|ruff: *(disable|ignore|noqa)|type: *ignore).*|@ts-(expect-error|ignore|nocheck).*|biome-ignore.*|(c8|istanbul|v8) +ignore.*|(eslint|oxlint)-disable.*|prettier-ignore.*|#!?\[ *((allow|expect) *\(|cfg_attr *\(.*(allow|expect) *\(|rustfmt::skip).*'
list_suppressions() { grep -oE "$suppressions" | sort; }
field() { printf '%s' "$input" | jq -r "$1 // empty"; }

cd "$(field .cwd)" || exit 0
config=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)/coding-standards.sh
[ -f "$config" ] || exit 0
. "$config"
root=$(git rev-parse --show-toplevel)
cd "$root" || exit 0
