list_new_problems() {
  jq -r --slurpfile old "$work/old.json" '
    def place: "\(.key)\n\(.code)";
    ($old[0] | group_by(.key) | map({key: .[0].key, value: length}) | from_entries) as $known
    | ($old[0] | map({key: place, value: true}) | from_entries) as $places
    | group_by(.key) | map(sort_by($places[place] != true) | .[($known[.[0].key] // 0):][])
    | sort_by(.file, .line)[] | .shown' "$work/new.json"
}

describe_problems() { jq 'map(. + {key: "\(.file): \(.text)", shown: "\(.file):\(.line): \(.text)"})'; }

add_code() {
  cat > "$work/found.json"
  jq -r '.[].file' "$work/found.json" | sort -u | while IFS= read -r file; do
    jq -Rn --arg file "$file" '{($file): [inputs | rtrimstr("\r")]}' < "$1/$file"
  done | jq -s 'add // {}' > "$work/lines.json"
  jq --slurpfile lines "$work/lines.json" 'map(. + {code: ($lines[0][.file][.line - 1] // "")})' "$work/found.json" | add_function_names
}

add_function_names() {
  jq 'def find_function: first(
      capture("\\b(def|function\\*?)\\s+(?<name>[\\w$]+)"),
      capture("\\b(const|let|var)\\s+(?<name>[\\w$]+)[^=]*=\\s*(async\\s*)?(function|\\(|[\\w$]+\\s*=>)"),
      capture("^\\s*((public|private|protected|static|async|override|get|set)\\s+)*(?!(if|for|while|switch|catch|return)\\b)(?<name>[\\w$#]+)\\s*(<[^>]*>)?\\([^;]*\\{\\s*$")
    ).name // "";
    map(.key += " \(.code | find_function)")'
}

copy_old_code() {
  mkdir -p "$work/old"
  git archive "$1" | tar -x -C "$work/old"
}

copy_old_files() {
  mkdir "$work/old"
  while IFS= read -r file; do
    git cat-file -e "$1:$file" 2>/dev/null || continue
    mkdir -p "$work/old/$(dirname "$file")"
    git show "$1:$file" > "$work/old/$file"
  done
}
