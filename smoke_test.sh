#!/usr/bin/env bash
# Live smoke test: annotate a repeatable sample, then run structural and review QA.
# If an ayah fails validation after retries, annotate.py stops, records the failure, and exits 1.
set -euo pipefail
cd "$(dirname "$0")"

MODEL="${MODEL:-openai/gpt-6-luna}"
TAG="${TAG:-gpt6_luna_smoke}"
SEED="${SEED:-2026}"
: "${OPENROUTER_API_KEY:?export OPENROUTER_API_KEY=sk-or-... first}"

mkdir -p "runs/$TAG"
# Make the sample once and retain it on resume so the same ayahs are used.
if [[ ! -f "runs/$TAG/pilot.txt" ]]; then
  python3 tools/sample_ayahs.py \
    --include '67,2:255,2:282,2:286,4:176,5:106-107' \
    --per-band '1-10:2,11-20:2,21-30:2,31-40:2,41-50:2,51-60:2,61-70:2,71-80:2,81-90:2,91-100:2,101-110:2,111-120:2,121-130:2' \
    --seed "$SEED" --out "runs/$TAG/pilot.txt"
fi

# One simple generation path. The runner does source preflight and post-generation QA itself.
python3 annotate.py --tag "$TAG" --model "$MODEL" --pilot "runs/$TAG/pilot.txt" --workers 2

# Write a non-blocking manual review-candidate report.
python3 tools/review_flags.py \
  --annotations-dir "runs/$TAG/annotations" \
  --out "runs/$TAG/review_flags.md" > /dev/null

echo "LIVE SMOKE TEST PASSED -> runs/$TAG/annotations/"
