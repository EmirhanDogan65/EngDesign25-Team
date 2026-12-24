#!/usr/bin/env bash
# Runs every check in a clean clone of HEAD (no API key) and writes evidence/v2/*.log and screenshots.
# Usage: bash checks/make_evidence.sh
set -euo pipefail
ROOT=$(git rev-parse --show-toplevel)
OUT="$ROOT/evidence/v2"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
git clone -q "$ROOT" "$TMP/EngDesign25"
cd "$TMP/EngDesign25"
export GEMINI_API_KEY=''
COMMIT=$(git rev-parse HEAD)
python3 -m unittest discover -v > "$OUT/unit.log" 2>&1
python3 checks/invariants.py > "$OUT/sql.log" 2>&1
python3 checks/verify.py --browser > "$OUT/browser.log" 2>&1
python3 checks/calibrate.py > "$OUT/calibration.log" 2>&1
python3 checks/experiment.py > "$OUT/replay.log" 2>&1
if cmp -s evidence/v2/search.json "$ROOT/evidence/v2/search.json"; then
  echo "SHA-256 eşit, kayıtlı vektörler ile çevrimdışı tekrar" >> "$OUT/replay.log"
else
  echo "UYARI: search.json farklı" >> "$OUT/replay.log"
fi
sha256sum evidence/v2/search.json | sed 's#  #  #' >> "$OUT/replay.log"
rm -rf "$OUT/screens"; mkdir -p "$OUT/screens"
python3 checks/capture.py --out "$OUT/screens" > "$OUT/capture.log" 2>&1
{
  echo "Product $COMMIT"
  date -Iseconds
  python3 --version
  python3 -c "import sqlite3; print('SQLite', sqlite3.sqlite_version)"
  python3 - <<'PYBROWSER'
from playwright.sync_api import sync_playwright
from checks.browser_launch import launch
with sync_playwright() as p:
    browser = launch(p)
    print("Chromium", browser.version)
    browser.close()
PYBROWSER
} > "$OUT/version.txt"
echo "Kanıtlar yazıldı: $OUT ($COMMIT)"
