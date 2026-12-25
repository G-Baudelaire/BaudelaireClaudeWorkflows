#!/bin/sh
. "$(dirname "$0")/common.sh"
path=$(field .tool_input.file_path)

ask() {
  jq -n --arg reason "$1" '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "ask", permissionDecisionReason: $reason}}'
  exit 0
}

case $(basename "$path") in
  .clippy.toml | clippy.toml | .flake8 | .gitleaks.toml | .gitleaksignore | .mypy.ini | mypy.ini | osv-scanner.toml | .pylintrc | pylintrc | pyrightconfig.json | .ruff.toml | ruff.toml | .rustfmt.toml | rustfmt.toml | \
    biome.json* | .oxlintrc.json* | .eslintrc* | .eslintignore | eslint.config.* | .prettierrc* | .prettierignore | prettier.config.* | tsconfig*.json | .pre-commit-config.yaml)
    ask "Allow this change to linter settings in $(basename "$path")?" ;;
  *.py | *.pyi | *.rs | *.ts | *.tsx | *.mts | *.cts) ;;
  *) exit 0 ;;
esac

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
if [ "$(field .tool_name)" = Write ]; then
  cat "$path" 2>/dev/null | list_suppressions > "$work/old"
else
  field .tool_input.old_string | list_suppressions > "$work/old"
fi
field '.tool_input.content // .tool_input.new_string' | list_suppressions > "$work/new"
added=$(comm -13 "$work/old" "$work/new")
[ -z "$added" ] || ask "Allow this suppression in $(basename "$path")?
$added"
