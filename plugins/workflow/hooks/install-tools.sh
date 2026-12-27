#!/bin/sh
set -eu
standards=$(cd "$(dirname "$0")/../standards" && pwd)
missing=$(for tool in curl jq npm uv; do command -v "$tool" > /dev/null || echo "$tool"; done)
[ -z "$missing" ] || { echo "Install these first:" $missing; exit 1; }
version=$(cat "$0" "$standards"/tools/* | shasum)
if [ "$version" = "$(cat "$1/version" 2>/dev/null)" ] && "$1/python/bin/uncomment" --version > /dev/null 2>&1; then
  echo "Tools already installed"
  exit 0
fi

mkdir -p "$1"
cp "$standards/tools/package.json" "$1"
npm install --prefix "$1" --no-audit --no-fund --silent
uv venv -q --clear --python 3.14 "$1/python"
uv pip install -q --python "$1/python" -r "$standards/tools/requirements.txt"
"$1/python/bin/uncomment" --version

platform=$(uname -sm | tr ' ' -)
grep -E "^($platform|any) " "$standards/tools/downloads.txt" | while read -r _ checksum url; do
  file=$1/$(basename "$url")
  echo "$checksum  $file" | shasum -a 256 -c - > /dev/null 2>&1 || curl -fsSL "$url" -o "$file"
  echo "$checksum  $file" | shasum -a 256 -c - > /dev/null
  case $url in
    *.tar.gz) tar -xzf "$file" -C "$1" gitleaks && rm "$file" ;;
    */osv-scanner_*) install -m 755 "$file" "$1/osv-scanner" && rm "$file" ;;
  esac
done
echo "$version" > "$1/version"
echo "Tools installed"
