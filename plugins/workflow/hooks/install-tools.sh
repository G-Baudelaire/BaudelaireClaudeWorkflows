#!/bin/sh
set -eu
standards=$(cd "$(dirname "$0")/../standards" && pwd)

main() {
  tools=$1
  require_programs
  version=$(cat "$0" "$standards"/tools/* | shasum)
  if are_installed; then echo "Tools already installed"; exit 0; fi
  install_packages
  download_programs
  echo "$version" > "$tools/version"
  echo "Tools installed"
}

require_programs() {
  missing=$(for program in curl jq npm uv; do command -v "$program" > /dev/null || echo "$program"; done)
  [ -z "$missing" ] || { echo "Install these first:" $missing; exit 1; }
}

are_installed() {
  [ "$version" = "$(cat "$tools/version" 2>/dev/null)" ] && "$tools/python/bin/uncomment" --version > /dev/null 2>&1
}

install_packages() {
  mkdir -p "$tools"
  cp "$standards/tools/package.json" "$tools"
  npm install --prefix "$tools" --no-audit --no-fund --silent
  uv venv -q --clear --python 3.14 "$tools/python"
  uv pip install -q --python "$tools/python" -r "$standards/tools/requirements.txt"
  "$tools/python/bin/uncomment" --version
}

download_programs() {
  platform=$(uname -sm | tr ' ' -)
  grep -E "^($platform|any) " "$standards/tools/downloads.txt" | while read -r _ checksum url; do
    file=$tools/$(basename "$url")
    matches_checksum 2> /dev/null || curl -fsSL "$url" -o "$file"
    matches_checksum
    unpack
  done
}

matches_checksum() { echo "$checksum  $file" | shasum -a 256 -c - > /dev/null; }

unpack() {
  case $url in
    *.tar.gz) tar -xzf "$file" -C "$tools" gitleaks; rm "$file" ;;
    */osv-scanner_*) install -m 755 "$file" "$tools/osv-scanner"; rm "$file" ;;
  esac
}

main "$@"
