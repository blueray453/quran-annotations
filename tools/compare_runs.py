#!/usr/bin/env python3
"""Compare completed or partial annotation runs produced by annotate.py.

Usage: python3 tools/compare_runs.py runs/base runs/candidate [runs/third]
This is a descriptive comparison, not a model-quality score.
"""
import argparse
import glob
import json
import os
from collections import Counter


def read_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return default


def read_jsonl(path):
    rows = []
    try:
        with open(path, encoding='utf-8') as fh:
            for line_no, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    rows.append({'_parse_error': f'line {line_no}: {exc}'})
    except OSError:
        pass
    return rows


def inspect_run(path):
    status = read_json(os.path.join(path, 'run_status.json'), {}) or {}
    raw_files = sorted(glob.glob(os.path.join(path, 'raw', '*.json')))
    chunk_sizes, models = [], Counter()
    ayah_count = word_count = chunk_count = attempt_count = 0
    costs = prompt_tokens = completion_tokens = 0.0
    first_pass = retry_resolved = 0
    malformed = []

    for raw_path in raw_files:
        raw = read_json(raw_path)
        if not isinstance(raw, dict):
            malformed.append(os.path.basename(raw_path))
            continue
        chunks = raw.get('chunks')
        if not isinstance(chunks, list):
            malformed.append(os.path.basename(raw_path))
            continue
        ayah_count += 1
        chunk_count += len(chunks)
        if raw.get('model'):
            models[raw['model']] += 1
        positions = [w for chunk in chunks for w in (chunk.get('words') or [])]
        word_count += len(set(positions))
        chunk_sizes.extend(len(chunk.get('words') or []) for chunk in chunks)
        attempts = raw.get('attempts') or []
        n_attempts = raw.get('attempt_count') or len(attempts) or 1
        attempt_count += n_attempts
        if n_attempts == 1:
            first_pass += 1
        else:
            retry_resolved += 1
        for attempt in attempts:
            usage = attempt.get('usage') or {}
            costs += float(usage.get('cost') or 0)
            prompt_tokens += float(usage.get('prompt_tokens') or 0)
            completion_tokens += float(usage.get('completion_tokens') or 0)

    # Legacy runs may only have a retries.jsonl summary; use it where raw attempt counts are absent.
    retries = read_jsonl(os.path.join(path, 'retries.jsonl'))
    qa = read_json(os.path.join(path, 'qa_report.json'), {}) or {}
    failures = sorted(glob.glob(os.path.join(path, 'failures', '*.json')))
    qa_summary = qa.get('summary', {}) if isinstance(qa, dict) else {}
    n_chunks = len(chunk_sizes)
    return {
        'path': path,
        'tag': os.path.basename(os.path.normpath(path)),
        'status': status.get('status', 'unknown'),
        'model': ', '.join(sorted(models)) or status.get('model') or 'unknown',
        'ayahs': ayah_count,
        'words': word_count,
        'chunks': chunk_count,
        'attempts': attempt_count,
        'first_pass_ayahs': first_pass,
        'retry_resolved_ayahs': retry_resolved,
        'retry_log_entries': len(retries),
        'failures': len(failures),
        'mean_words_per_chunk': (sum(chunk_sizes) / n_chunks) if n_chunks else 0,
        'one_word_chunks_pct': (100 * sum(1 for size in chunk_sizes if size == 1) / n_chunks) if n_chunks else 0,
        'over_four_word_chunks_pct': (100 * sum(1 for size in chunk_sizes if size > 4) / n_chunks) if n_chunks else 0,
        'cost_usd': costs,
        'prompt_tokens': int(prompt_tokens),
        'completion_tokens': int(completion_tokens),
        'qa_failures': qa_summary.get('failures', 'not run'),
        'qa_warnings': qa_summary.get('warnings', 'not run'),
        'malformed_raw_files': malformed,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_dirs', nargs='+')
    parser.add_argument('--json-out', help='optional path for complete comparison metrics')
    args = parser.parse_args()
    if len(args.run_dirs) < 2:
        parser.error('provide at least two run directories')

    runs = [inspect_run(path) for path in args.run_dirs]
    columns = [
        ('status', 'status'), ('model', 'model'), ('ayahs', 'ayahs'), ('words', 'words'),
        ('chunks', 'chunks'), ('attempts', 'attempts'), ('first pass', 'first_pass_ayahs'),
        ('retried', 'retry_resolved_ayahs'), ('failed', 'failures'),
        ('mean words/chunk', 'mean_words_per_chunk'), ('1-word chunks %', 'one_word_chunks_pct'),
        ('>4-word chunks %', 'over_four_word_chunks_pct'), ('cost USD', 'cost_usd'),
        ('QA fails', 'qa_failures'), ('QA warns', 'qa_warnings'),
    ]
    header = ['metric'] + [r['tag'] for r in runs]
    rows = []
    for label, key in columns:
        vals = []
        for run in runs:
            value = run[key]
            if isinstance(value, float):
                value = f'{value:.2f}' if key.endswith('_pct') or key == 'mean_words_per_chunk' else f'${value:.4f}'
            vals.append(str(value))
        rows.append([label] + vals)
    widths = [max(len(header[i]), *(len(row[i]) for row in rows)) for i in range(len(header))]
    print('  '.join(v.ljust(width) for v, width in zip(header, widths)))
    for row in rows:
        print('  '.join(v.ljust(width) for v, width in zip(row, widths)))

    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, 'w', encoding='utf-8') as fh:
            json.dump({'runs': runs}, fh, ensure_ascii=False, indent=2)
        print(f'\nwrote {args.json_out}')
    print('\nChunk-size percentages are descriptive only. Review QA reports and the actual annotations; do not treat smaller chunks or lower cost as quality scores.')


if __name__ == '__main__':
    main()
