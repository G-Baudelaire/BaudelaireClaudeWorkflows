list_new_problems() {
  jq -r --slurpfile old "$work/old.json" '
    ($old[0] | group_by(.key) | map({key: .[0].key, value: length}) | from_entries) as $known
    | group_by(.key) | map(sort_by(. as $new | any($old[0][]; .key == $new.key and .code == $new.code) | not) | .[($known[.[0].key] // 0):][])
    | sort_by(.file, .line)[] | .shown' "$work/new.json"
}

add_code() {
  cat > "$work/found.json"
  jq -r '.[].file' "$work/found.json" | sort -u | while IFS= read -r file; do
    jq -Rn --arg file "$file" '{($file): [inputs]}' < "$1/$file"
  done | jq -s 'add // {}' > "$work/lines.json"
  jq --slurpfile lines "$work/lines.json" 'map(. + {code: $lines[0][.file][.line - 1]})' "$work/found.json"
}

describe_problems() { jq 'map(. + {key: "\(.file): \(.text)", shown: "\(.file):\(.line): \(.text)"})'; }

copy_old_code() {
  mkdir "$work/old"
  git archive "$1" | tar -x -C "$work/old"
}
