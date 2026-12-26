#!/usr/bin/env bash
# No database connection. Preserve cached inputs when the upstream dump rotates.
set -euo pipefail
cd "$(dirname "$0")/../.."
fetch() {
  if [[ ! -f $1 ]]; then
    curl --proto "=https" --proto-redir "=https" -fsSL --retry 2 -o "$1.part" "$2"
    mv "$1.part" "$1"
  fi
}
base=https://dexonline.ro/static/download
mkdir -p build
fetch build/loc-baza-6.0.zip $base/scrabble/loc-baza-6.0.zip
fetch build/loc-flexiuni-6.0.zip $base/scrabble/loc-flexiuni-6.0.zip
fetch build/dex.sql.gz "${LOC_DEX_SNAPSHOT_URL:-$base/dex-database.sql.gz}"
shasum -a 256 -c scripts/loc/sources.sha256
