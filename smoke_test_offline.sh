#!/usr/bin/env bash
# Offline integrity test: no API key, no model calls, no modification of bundled data.
set -euo pipefail
cd "$(dirname "$0")"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

python3 qa.py --annotations-dir annotations --report "$TMP_DIR/qa_report.json"
python3 tools/review_flags.py --annotations-dir annotations --out "$TMP_DIR/review_flags.md" > "$TMP_DIR/review_flags.stdout"
python3 tools/export_evidence.py \
  --annotations-dir annotations \
  --out-dir "$TMP_DIR/evidence"
python3 build.py \
  --annotations-dir annotations \
  --out-dir "$TMP_DIR/data" \
  --source-audit-report "$TMP_DIR/qa_report.json" \
  --surah 67

python3 - "$TMP_DIR" <<'PY'
import json
import os
import sys
root = sys.argv[1]
qa = json.load(open(os.path.join(root, 'qa_report.json'), encoding='utf-8'))
assert qa['summary']['failures'] == 0, qa['summary']
en = json.load(open(os.path.join(root, 'data', 'surah-067.json'), encoding='utf-8'))
bn = json.load(open(os.path.join(root, 'data', 'bn', 'surah-067.json'), encoding='utf-8'))
expected = {'ayahs': 30, 'words': 333, 'chunks': 213}
for label, doc in [('English', en), ('Bangla', bn)]:
    actual = {k: doc['counts'][k] for k in expected}
    assert actual == expected, (label, actual)
manifest = json.load(open(os.path.join(root, 'evidence', 'manifest.json'), encoding='utf-8'))
assert (manifest['ayah_count'], manifest['arabic_word_count'], manifest['chunk_count']) == (30, 333, 213)
print('\nOFFLINE SMOKE TEST PASSED: QA has no failures; English/Bangla build and evidence export match 30 ayahs / 333 words / 213 chunks.')
print(f"QA warnings: {qa['summary']['warnings']} (existing source/prototype warnings are reported, not hidden).")
PY
