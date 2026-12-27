find_changes() {
  find_branch_point
  changed=$(list_changed "${commit:-HEAD}")
  export changed
}

find_branch_point() {
  commit=$(git merge-base "origin/$base" HEAD 2>/dev/null || git merge-base "$base" HEAD 2>/dev/null)
}

list_changed() {
  git -c core.quotepath=off diff --name-only --diff-filter=d "$1"
  list_untracked
}

list_untracked() { git -c core.quotepath=off ls-files --others --exclude-standard -- . ':(exclude).claude/worktrees'; }

has_changes() { [ -n "$changed" ] || ! git diff --quiet "$commit" 2>/dev/null; }

explain_unready() {
  [ -z "$config_error" ] || { echo "Correct this mistake in the config: $config_error"; return; }
  [ -n "$commit" ] || echo "No commit is shared with ${base:-a base branch}. Fetch that branch, or correct base in $config"
}

list_uncommitted() { git status --porcelain -- . ':(exclude).claude/worktrees'; }

list_silenced() {
  suppressed=$(find_new_suppressions)
  [ -z "$suppressed" ] || printf 'New suppressions on this branch:\n%s\n' "$suppressed"
  settings=$(find_linter_settings)
  [ -z "$settings" ] || printf 'Linter settings changed on this branch:\n%s\n' "$settings"
}

find_new_suppressions() {
  printf '%s\n' "$changed" | grep -E '\.(pyi?|rs|[cm]?tsx?)$' | while IFS= read -r file; do
    git show "$commit:$file" 2>/dev/null | list_suppressions > "$work/old"
    list_suppressions < "$file" | comm -13 "$work/old" - | sed "s|^|$file: |"
  done
}

list_suppressions() {
  suppressions='gitleaks:allow|# *(flake8: *noqa|fmt: *(off|skip)|mypy:|noqa|nosec|pragma: *no *cover|pylint: *(disable|skip-file)|pyright:|ruff: *(disable|ignore|noqa)|type: *ignore).*|@ts-(expect-error|ignore|nocheck).*|biome-ignore.*|(c8|istanbul|v8) +ignore.*|(eslint|oxlint)-disable.*|prettier-ignore.*|#!?\[ *((allow|expect) *\(|cfg_attr *\(.*(allow|expect) *\(|rustfmt::skip).*'
  grep -oE "$suppressions" | sort
}

find_linter_settings() {
  linter_settings='(^|/)(\.?(clippy|ruff|rustfmt)\.toml|\.flake8|\.gitleaks(\.toml|ignore)|\.?mypy\.ini|osv-scanner\.toml|\.?pylintrc|pyrightconfig\.json|biome\.jsonc?|\.oxlintrc\.jsonc?|\.(eslint|prettier)(rc[^/]*|ignore)|(eslint|prettier)\.config\.[^/]*|tsconfig[^/]*\.json|\.pre-commit-config\.yaml)$'
  printf '%s\n' "$changed" | grep -E "$linter_settings"
}
