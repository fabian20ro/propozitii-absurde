#!/usr/bin/env bash
# No database connection. Preserve cached inputs when the upstream dump rotates.
set -euo pipefail
cd "$(dirname "$0")/../.."
./gradlew downloadDictionary
fetch() {
  if [[ ! -f $1 ]]; then
    curl -fsSL --retry 2 -o "$1.part" "https://dexonline.ro/static/download/$2"
    mv "$1.part" "$1"
  fi
}
mkdir -p build
fetch build/loc-flexiuni-5.0.zip scrabble/loc-flexiuni-5.0.zip
fetch build/dex.sql.gz dex-database.sql.gz
shasum -a 256 -c scripts/loc/sources.sha256
python3 scripts/loc/loc.py
./gradlew prepareLoc
python3 scripts/loc/loc_report.py
shasum -a 256 -c scripts/loc/outputs.sha256
