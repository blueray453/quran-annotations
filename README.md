# Quran Arabic phrase-chunk annotation (English + Bangla)

Each ayah is segmented once from Arabic into small, contiguous syntactic/semantic chunks. Every
chunk has Arabic word positions, an English fragment, and a Bangla fragment. English and Bangla
are two translations of the **same Arabic spans**; they are not segmented independently.

The generation path is intentionally simple: **`annotate.py` is the only annotation runner**.
Quality assurance is more extensive and lives in independent scripts. Current conventions are
`CONVENTIONS.md` v4.3.

## Core files

| File | Purpose |
| --- | --- |
| `annotate.py` | Single per-ayah annotation runner; default model is GPT-6 Luna through OpenRouter |
| `qa.py` | Hard structural, source-integrity, and exact English/Bangla alignment checks |
| `source_audit.py` | Audits every pinned source, format, cross-corpus coverage, and known exceptions |
| `build.py` | Builds reader JSON under `data/` from annotations |
| `tools/review_flags.py` | Non-blocking chunk-boundary and Bangla-register review candidates |
| `tools/compare_runs.py` | Descriptive comparison of two or more saved annotation runs |
| `tools/export_evidence.py` | Exports Arabic source words, glosses, references, and final EN/BN chunks for review |
| `tools/semantic_audit.py` | Optional second-pass model review of span-level translation faithfulness; never edits annotations |
| `tests/` | Regression and QA tests, including difficult-ayah review anchors |
| `smoke_test_offline.sh` | No-key test of source QA, annotation QA, reader build, and evidence export |
| `smoke_test.sh` | Live sample annotation using GPT-6 Luna by default |
| `CONVENTIONS.md`, `prompts/` | Annotation rules and prompt template |
| `sources/`, `sources.lock.yaml` | Read-only inputs; 23 data files pinned by SHA-256 |
| `annotations/`, `data/` | Bundled Al-Mulk (67) reference sample only |
| `runs/<tag>/` | Source audit, raw model calls, status, QA reports, and generated annotations for each run |

## Requirements and model

- Python 3.10 or newer.
- An OpenRouter API key for generation.
- Default model: `openai/gpt-6-luna` (GPT-6 Luna).

```bash
export OPENROUTER_API_KEY=sk-or-...
# Optional override; default is openai/gpt-6-luna
export MODEL=openai/gpt-6-luna
```

You can also choose a model explicitly using `--model`. The selected model is recorded in
`run_status.json`, annotation provenance, and raw attempt records.

## Generate annotations

```bash
# A small test sample using GPT-6 Luna
./smoke_test.sh

# One surah
python3 annotate.py --tag mulk --surah 67

# Selected ayahs
python3 annotate.py --tag selected --ayahs "2:255,2:282-286"

# A pilot file (one surah, ayah, or range per line)
python3 annotate.py --tag pilot --pilot pilot.txt

# Entire Quran
python3 annotate.py --tag full --all --workers 2
```

### Failure and resume behavior

Each ayah is requested and validated independently. Invalid output receives up to two retries by
default. If an ayah is still invalid, generation **stops with exit code 1**. The runner writes the
exact prompts, provider replies, attempts, and validation errors under `runs/<tag>/failures/`,
plus `STOPPED.md` and `run_status.json`. Requests that were already in flight may finish, but no
new work is intentionally started after the stop signal is observed. Successfully validated
ayahs are retained and may be resumed by running the **same command with the same tag** after
addressing the cause. A stopped run is explicitly marked incomplete and must not be published as
complete.

The runner performs source preflight before making model requests and structural QA after
merging. A source-integrity failure blocks generation. A post-generation QA failure marks the
run `qa_failed` and returns a non-zero exit code. Warning-only reports are retained and surfaced
as `complete_with_warnings` rather than being hidden.

## Quality assurance

### What is automatically enforced

`qa.py` treats the following as hard failures:

- Missing, duplicated, reordered, overlapping, non-contiguous, or out-of-range Arabic word spans.
- A chunk list that does not tile every annotated ayah's real Arabic words exactly once.
- Missing English or Bangla annotation files/ayahs, extra overlay ayahs, or differing chunk counts.
- Any difference between the English and Bangla chunk word positions.
- Empty fragments, wrong scripts, forbidden religious terminology, invalid schema/conventions metadata, and malformed annotation structures.
- Source hash changes, invalid source formats, unexpected corpus-coverage gaps, and cross-source inconsistencies.

A source may have a known, explicitly documented exception. Those are warnings with exact keys;
new/unexpected omissions, corrupt files, or changed hashes are failures. Source warnings are not
silently suppressed. The complete JSON report includes metrics and affected-ayah lists where
applicable.

### Current known source warnings

The pinned source set currently has no hash or file-integrity failures. The audit does report:

- Redistribution/licensing status is still `unverified-pending` for several source families.
  This is a release/legal review item; the audit does not infer permission from a source being
  publicly downloadable.
- English and Bangla word-by-word glosses are absent at `2:181:4`, `8:6:5`, and `13:37:9`.
- The Bangla ayah-number marker gloss is absent at `2:181:15`.
- The audio source contains 364 out-of-range segments across 361 ayahs and 195 repeated-word
  segments across 61 ayahs. `build.py` reports how these are merged, mapped, or left unmapped;
  they are warnings, not missing real-word audio slots.

These known cases are distinguished from new or unexpected source defects. Every run writes the
source preflight report to `runs/<tag>/source_audit.json`.

### Commands

```bash
# Full bundled QA (sources + annotation structure + EN/BN alignment)
python3 qa.py --annotations-dir annotations --report qa_report.json

# Source-only audit
python3 qa.py --sources-only --report source_audit.json

# Test another output directory
python3 qa.py --annotations-dir runs/my_run/annotations --report runs/my_run/qa_report.json

# No-key end-to-end check of bundled Al-Mulk data
./smoke_test_offline.sh

# Automated regression suite
python3 -m unittest discover -s tests -v
```

### Human review candidates

`tools/review_flags.py` scans for suspicious stand-alone connectors, fragments ending in dependent
words, possible conditional/predicate boundary issues, forbidden terminology, and Bangla address
register mismatches relative to the reference translation. It writes a Markdown report and shows
source Arabic plus both translations around each candidate.

These are **non-blocking hints**, not automatic judgments. It does not use word-count averages or
simple word-overlap to declare a translation incomplete. A flagged fragment may be valid in
context; a human reviewer decides whether a boundary or translation needs correction.

```bash
python3 tools/review_flags.py \
  --annotations-dir runs/my_run/annotations \
  --out runs/my_run/review_flags.md
```

## Optional research and evidence tools

### Compare annotation runs

Compare model runs or prompt/convention revisions using saved attempts and QA reports. The tool
reports coverage, chunks, retry frequency, failures, chunk-size distribution, model, token usage,
cost (when supplied by the provider), and QA warnings/failures. It is descriptive, **not an
automatic quality score**.

```bash
python3 tools/compare_runs.py runs/run_a runs/run_b --json-out runs/comparison.json
```

### Export review evidence

Creates three files: `source_trace.jsonl` (exact Arabic words, glosses, and reference translations),
`final_chunks_with_arabic.jsonl` (each final English/Bangla chunk beside its source Arabic span),
and `manifest.json` (counts and provenance notes). It refuses to export if the overlay is missing
or the spans fail to align/tile. Exact prompts and raw model responses remain in `runs/<tag>/raw/`;
the exporter does not invent or reconstruct unavailable model outputs.

```bash
python3 tools/export_evidence.py \
  --annotations-dir runs/my_run/annotations \
  --run-dir runs/my_run \
  --out-dir runs/my_run/evidence
```

### What does `semantic_audit.py` do?

This is an **optional second opinion from a language model**. It reviews each selected ayah at the
chunk/span level and looks for candidate issues such as:

- An English or Bangla fragment omitting part of the assigned Arabic meaning.
- A fragment importing meaning from a neighbouring chunk.
- Meaning duplicated across two chunks.
- A mistranslation of the Arabic span.
- A syntactic dependency that appears to have been broken by a boundary.
- English and Bangla conveying materially different meanings for the same Arabic span.

It first runs structural/source/alignment QA and refuses live audit calls if those checks fail.
It then sends the Arabic word spans, glosses, reference context, and current EN/BN chunks to the
model. It saves the prompt, raw response, parsed candidate issues, usage, and timing under a
separate audit directory. **It never edits annotations.**

This is not a proof of correctness or a replacement for a qualified human review. A model may
miss a real issue or flag a valid elliptical fragment. Because GPT-6 Luna is also the default
generation model, using it for the audit is not a fully independent second opinion; it may share
some blind spots. Use it on difficult or sampled ayahs when additional review is justified, not as
a mandatory step for every ayah or for every full-Quran run.

```bash
python3 tools/semantic_audit.py \
  --annotations-dir runs/my_run/annotations \
  --out-dir runs/my_run/semantic_audit \
  --ayahs "2:196,2:282,4:12,67:8,67:16,67:27,67:30"
```

The model defaults to `openai/gpt-6-luna`; `--model` can select a different reviewer model when a
more independent second opinion is desired. The original annotations remain unchanged.

## Current deliverable boundary

The repository includes a bundled Al-Mulk reference sample (30 ayahs, 333 Arabic words, 213
chunks) in English and Bangla. It does **not** include a completed full-Quran annotation corpus.
The scripts provide the workflow for generating and checking additional ayahs; running `--all`
will make the model calls and produce the larger deliverables.
