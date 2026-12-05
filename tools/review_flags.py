#!/usr/bin/env python3
"""Produce conservative annotation-review candidates (never edits or rejects annotations).

Structural coverage/alignment belongs to qa.py. This tool looks for a few high-confidence
English fragment shapes and Bangla address-register inconsistencies. It deliberately does not
use word-overlap heuristics to claim that meaning was omitted.
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from annotate import Src, terminology_flags  # noqa: E402

RESPECTFUL = re.compile(r'আপনি|আপনার|আপনাকে|বলুন|ফেরান|দেখুন')
PLAIN = re.compile(r'(?<![\u0980-\u09FF])(?:তুমি|তোমার|তোমাকে|বল|ফিরাও|দেখো)(?![\u0980-\u09FF])')
STANDALONE = {
    'if', 'when', 'and', 'or', 'then', 'of', 'to', 'from', 'for', 'with', 'in', 'on',
    'at', 'by', 'that', 'who', 'which', 'because', 'although', 'unless', 'after', 'before',
}
TRAILING = {
    'if', 'when', 'of', 'to', 'from', 'for', 'with', 'that', 'because', 'although',
    'unless', 'and', 'or',
}


def chunks(entry):
    if 'chunks' in entry:
        return entry['chunks']
    return [phrase for clause in entry.get('clauses', []) for phrase in clause.get('phrases', [])]


def syntactic_flags(chunk_list):
    flags = []
    for i, chunk in enumerate(chunk_list, 1):
        text = re.sub(r'^[\W_]+|[\W_]+$', '', (chunk.get('en') or '').strip().lower())
        tokens = re.findall(r"[a-z]+(?:['’][a-z]+)?", text)
        span = chunk.get('words') or []
        label = f"chunk {i} words {span[0]}-{span[-1]}" if span else f'chunk {i}'
        if len(tokens) == 1 and tokens[0] in STANDALONE:
            flags.append(f'{label}: standalone dependent/function word {tokens[0]!r}; inspect its boundary')
        elif tokens and tokens[-1] in TRAILING:
            flags.append(f'{label}: fragment ends with dependent word {tokens[-1]!r}; inspect the next boundary')
        if re.search(r'\b(?:then )?if is\b|\bso that if (?:errs|is)\b', text):
            flags.append(f'{label}: likely broken conditional construction; inspect subject/predicate grouping')
        if re.search(r'\b(?:becomes?|became|seems?|remains?)\s*$', text):
            flags.append(f'{label}: fragment ends with a linking verb; inspect whether its complement was split off')
        for issue in terminology_flags(chunk.get('en', ''), None):
            flags.append(f'{label}: {issue}')
    return list(dict.fromkeys(flags))


def register_flags(src, surah, ayah, bn_chunks):
    ref = src.tr_bn.get(f'{surah}:{ayah}', '') or ''
    bn_text = ' '.join(chunk.get('bn', '') for chunk in bn_chunks)
    ref_respectful, ref_plain = bool(RESPECTFUL.search(ref)), bool(PLAIN.search(ref))
    model_respectful, model_plain = bool(RESPECTFUL.search(bn_text)), bool(PLAIN.search(bn_text))
    flags = []
    if ref_respectful and not ref_plain and model_plain:
        flags.append('Bangla address register: reference is respectful (আপনি/আপনার/…ুন) but annotation uses তুমি/বল forms')
    elif ref_plain and not ref_respectful and model_respectful:
        flags.append('Bangla address register: reference uses তুমি/বল but annotation uses respectful আপনি forms')
    return flags


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--annotations-dir', default=os.path.join(ROOT, 'annotations'))
    parser.add_argument('--out', help='optional Markdown report path')
    args = parser.parse_args()

    src = Src()
    lines = [
        '# Annotation review candidates', '',
        'These are non-blocking review hints, not automatic claims of translation error. '
        'Run `python3 qa.py` separately for hard source, structure, and alignment checks.', '',
        'Word-count averages and WBW overlap are not used to infer missing meaning. '
        'Elliptical fragments may be valid when they correctly represent their Arabic span.', '',
    ]
    total_ayahs = total_chunks = total_flags = 0
    size_counts = {}
    candidate_sections = []

    for path in sorted(glob.glob(os.path.join(args.annotations_dir, 'surah-*.json'))):
        surah = int(os.path.basename(path)[6:9])
        en_doc = json.load(open(path, encoding='utf-8'))
        bn_path = os.path.join(args.annotations_dir, 'bn', os.path.basename(path))
        bn_doc = json.load(open(bn_path, encoding='utf-8')) if os.path.isfile(bn_path) else {'ayahs': {}}
        for ayah, en_entry in sorted(en_doc.get('ayahs', {}).items(), key=lambda x: int(x[0])):
            a = int(ayah)
            key = f'{surah}:{a}'
            en_chunks = chunks(en_entry)
            bn_chunks = chunks(bn_doc.get('ayahs', {}).get(ayah, {}))
            total_ayahs += 1
            total_chunks += len(en_chunks)
            for chunk in en_chunks:
                n = len(chunk.get('words') or [])
                size_counts[n] = size_counts.get(n, 0) + 1

            reasons = syntactic_flags(en_chunks)
            reasons += [f'Bangla chunk {i}: {issue}'
                        for i, chunk in enumerate(bn_chunks, 1)
                        for issue in terminology_flags('', chunk.get('bn', ''))]
            reasons += register_flags(src, surah, a, bn_chunks)
            if reasons:
                total_flags += 1
                section = [f'## {key}', '']
                for reason in dict.fromkeys(reasons):
                    section.append(f'- {reason}')
                section.append('')
                # Include source words and fragments so reviewers can assess the hint in context.
                for i, en_chunk in enumerate(en_chunks, 1):
                    positions = en_chunk.get('words') or []
                    ar = ' '.join(src.words(surah, a)[w - 1][1] for w in positions
                                  if 1 <= w <= src.n_words(surah, a))
                    bn_text = bn_chunks[i - 1].get('bn', '[missing Bangla chunk]') if i <= len(bn_chunks) else '[missing Bangla chunk]'
                    section.append(f'- Chunk {i}, words {positions}: `{ar}`')
                    section.append(f'  - EN: {en_chunk.get("en", "")}')
                    section.append(f'  - BN: {bn_text}')
                candidate_sections.extend(section)

    lines += [f'**Scanned:** {total_ayahs} ayahs, {total_chunks} chunks. **Ayahs with candidates:** {total_flags}.', '']
    lines += ['## Chunk-size description', '',
              '| Arabic words per chunk | Count |', '|---:|---:|']
    lines += [f'| {size} | {count} |' for size, count in sorted(size_counts.items())]
    lines += ['', '## Review candidates', '']
    lines += candidate_sections or ['No review candidates found.']
    lines += ['', '## Interpretation', '',
              '- A standalone connector or a fragment ending in a dependent word is a boundary-review candidate, not necessarily an error.',
              '- A chunk may be elliptical because the translation fragments align to Arabic spans; it need not be a complete sentence.',
              '- Do not split or merge chunks mechanically to achieve a target average length.',
              '- Structural tiling and English/Bangla boundary identity are hard failures in `qa.py`; semantic accuracy is a separate judgment.']

    report = '\n'.join(lines)
    print(report)
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, 'w', encoding='utf-8') as fh:
            fh.write(report + '\n')


if __name__ == '__main__':
    main()
