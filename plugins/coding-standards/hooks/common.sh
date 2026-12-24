[ "${CODING_STANDARDS:-on}" = off ] && exit 0
hooks=$(cd "$(dirname "$0")" && pwd)
input=$(cat)
field() { printf '%s' "$input" | jq -r "$1 // empty"; }

cd "$(field .cwd)" || exit 0
config=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)/coding-standards.sh
[ -f "$config" ] || exit 0
. "$config"
root=$(git rev-parse --show-toplevel)
cd "$root" || exit 0
