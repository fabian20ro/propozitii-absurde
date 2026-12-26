#!/usr/bin/env bash
# No database connection. Preserve cached inputs when the upstream dump rotates.
set -euo pipefail
cd "$(dirname "$0")/../.."
./gradlew downloadDictionary
python3 scripts/loc/loc.py
python3 -B scripts/loc/verbs.py > build/loc-verbs-summary.json
./gradlew prepareVerbMetadata
./gradlew prepareLoc
python3 scripts/loc/loc_report.py
shasum -a 256 -c scripts/loc/outputs.sha256
