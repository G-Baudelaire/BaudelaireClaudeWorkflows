already_passed() {
  passed=$(git rev-parse --absolute-git-dir)/coding-standards-passed
  code=$(describe_code | shasum)
  [ "$code" = "$(cat "$passed" 2>/dev/null)" ]
}

save_result() { echo "$code" > "$passed"; }

forget_result() { code= started=; }

describe_code() {
  echo "$commit"
  write_tree
  cat "$config"
}

write_tree() {
  objects=$(git rev-parse --path-format=absolute --git-path objects)
  mkdir -p "$work/objects"
  cp "$(git rev-parse --git-path index)" "$work/index" 2>/dev/null
  (
    export GIT_INDEX_FILE="$work/index" GIT_OBJECT_DIRECTORY="$work/objects" GIT_ALTERNATE_OBJECT_DIRECTORIES="$objects"
    git add -A 2>/dev/null && git rm -rfq --cached --ignore-unmatch .claude/worktrees 2>/dev/null && git write-tree 2>/dev/null
  ) || echo "unknown $(date +%s) $$"
}
