#!/usr/bin/env python3
"""Optional second-pass semantic/syntactic review of completed English/Bangla chunk annotations.

This asks a model to identify review candidates. It never edits translations or chunk boundaries.
Use it only after qa.py passes, preferably on selected difficult ayahs rather than every ayah.
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from annotate import Src, parse_spec, terminology_flags  # noqa: E402

API = 'https://openrouter.ai/api/v1/chat/completions'

SYSTEM = r"""You are a careful Quranic Arabic phrase-alignment reviewer.
Audit the supplied final English and Bangla chunk annotations against the exact numbered Arabic source words.
Do not rewrite, resegment, or silently repair the annotations. Return candidate findings only.

The target is the smallest VALID local Arabic syntactic-semantic unit, not the smallest possible word count.
Flag a split only when it breaks a necessary local dependency or makes a fragment misleading. Elliptical
fragments are allowed when their meaning is correctly aligned. Do not demand that each fragment be a complete
English or Bangla sentence.

For each chunk, assess whether its English and Bangla fragments convey all and only the meaning of the Arabic
words assigned to that chunk. Look for meaning moved to a neighbour, duplicated, omitted, or added without
support. Check nearby boundaries for stranded particles, auxiliaries, subjects, predicates, complements, and
conditional constructions. Do not use word-count averages as a quality target. Reference translations and WBW
glosses are context only, not authorities for segmentation.

Mandatory terminology: English must not use God/gods/Lord/lords/lordship/deity/deities. Use Allah, Rabb, and
ilah/ilahs according to the Arabic. Bangla must use আল্লাহ / রব / ইলাহ according to the Arabic; never ঈশ্বর,
প্রভু, or খোদা.

Be conservative. A possible issue is not a proven error. Do not flag a valid elliptical fragment merely because
it is incomplete in isolation. Explain the Arabic evidence and affected chunk indices.

Return exactly one JSON object:
{"issues":[{"category":"meaning_omission|meaning_borrowing_or_duplication|syntactic_dependency|translation_mistranslation|terminology|english_bangla_mismatch","severity":"high|medium|low","chunk_indices":[1],"explanation":"...","suggested_action":"..."}]}
Use an empty issues array when no issue is found. Do not supply replacement translations.
"""

ALLOWED_CATEGORIES = {
    'meaning_omission', 'meaning_borrowing_or_duplication', 'syntactic_dependency',
    'translation_mistranslation', 'terminology', 'english_bangla_mismatch',
}
ALLOWED_SEVERITIES = {'high', 'medium', 'low'}


def chunks(entry):
    if 'chunks' in entry:
        return entry['chunks']
    return [phrase for clause in entry.get('clauses', []) for phrase in clause.get('phrases', [])]


def parse_json(text):
    cleaned = re.sub(r'^```(?:json)?\s*|\s*```$', '', (text or '').strip())
    decoder = json.JSONDecoder()
    for index, char in enumerate(cleaned):
        if char == '{':
            try:
                obj, _ = decoder.raw_decode(cleaned, index)
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                continue
    raise ValueError('model response did not contain a valid JSON object')


def make_user(src, surah, ayah, en_entry, bn_entry):
    source_words = src.words(surah, ayah)
    en_chunks, bn_chunks = chunks(en_entry), chunks(bn_entry)
    lines = [f'Ayah: {surah}:{ayah}', 'Exact Arabic source words and word-by-word glosses:']
    for word_no, arabic, en_wbw, bn_wbw in source_words:
        lines.append(f'{word_no}. {arabic} — EN WBW: {en_wbw} — BN WBW: {bn_wbw}')
    lines.append('\nFinal chunks (chunk positions are fixed for this review):')
    for index, en_chunk in enumerate(en_chunks, 1):
        positions = en_chunk.get('words', [])
        arabic_span = ' '.join(source_words[word - 1][1] for word in positions
                               if isinstance(word, int) and 1 <= word <= len(source_words))
        bn = bn_chunks[index - 1].get('bn') if index <= len(bn_chunks) else '[missing Bangla chunk]'
        lines.append(f'Chunk {index}; source positions {positions}; Arabic: {arabic_span}')
        lines.append(f'  English: {en_chunk.get("en", "")}')
        lines.append(f'  Bangla: {bn}')
    key = f'{surah}:{ayah}'
    lines.append('\nReference translations (context only; not segmentation authority):')
    lines.append('English: ' + str(src.tr_en.get(key) or '[not available]'))
    lines.append('Bangla: ' + str(src.tr_bn.get(key) or '[not available]'))
    return '\n'.join(lines)


def call_model(model, user, max_tokens):
    body = {
        'model': model,
        'temperature': 0,
        'max_tokens': max_tokens,
        'usage': {'include': True},
        'messages': [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': user}],
    }
    request = urllib.request.Request(
        API,
        data=json.dumps(body).encode('utf-8'),
        headers={
            'Authorization': f"Bearer {os.environ['OPENROUTER_API_KEY']}",
            'Content-Type': 'application/json',
            'X-Title': 'quran-bangla-semantic-audit',
        },
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        payload = json.loads(response.read().decode('utf-8'))
    if 'error' in payload:
        raise RuntimeError(json.dumps(payload['error'], ensure_ascii=False))
    choices = payload.get('choices') or []
    if not choices:
        raise RuntimeError('provider response contains no choices')
    message = choices[0].get('message') or {}
    text = message.get('content') or ''
    if not text.strip():
        raise RuntimeError('empty semantic audit response')
    return text, payload


def validate_issues(parsed, chunk_count):
    issues = parsed.get('issues') if isinstance(parsed, dict) else None
    if not isinstance(issues, list):
        raise ValueError('audit JSON must contain an issues array')
    validated = []
    for index, issue in enumerate(issues, 1):
        if not isinstance(issue, dict):
            raise ValueError(f'issue {index} must be an object')
        category, severity = issue.get('category'), issue.get('severity')
        if category not in ALLOWED_CATEGORIES:
            raise ValueError(f'issue {index} has invalid category {category!r}')
        if severity not in ALLOWED_SEVERITIES:
            raise ValueError(f'issue {index} has invalid severity {severity!r}')
        positions = issue.get('chunk_indices')
        if not isinstance(positions, list) or not positions or any(
                not isinstance(p, int) or isinstance(p, bool) or p < 1 or p > chunk_count for p in positions):
            raise ValueError(f'issue {index} has invalid chunk_indices {positions!r}')
        if not isinstance(issue.get('explanation'), str) or not issue['explanation'].strip():
            raise ValueError(f'issue {index} has no explanation')
        validated.append({
            'category': category,
            'severity': severity,
            'chunk_indices': positions,
            'explanation': issue['explanation'],
            'suggested_action': str(issue.get('suggested_action') or 'Human review'),
        })
    return validated


def write_json(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(value, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--annotations-dir', required=True)
    parser.add_argument('--out-dir', required=True)
    parser.add_argument('--model', default='openai/gpt-6-luna')
    parser.add_argument('--ayahs', default='', help='optional list/range, e.g. 2:196,2:282,67:7-11')
    parser.add_argument('--max-tokens', type=int, default=3500)
    args = parser.parse_args()

    if not os.environ.get('OPENROUTER_API_KEY'):
        parser.error('set OPENROUTER_API_KEY before running this optional paid audit')

    # Verify hard structure and source alignment before any audit calls are spent.
    import subprocess
    qa = subprocess.run([
        sys.executable, os.path.join(ROOT, 'qa.py'), '--annotations-dir', args.annotations_dir,
        '--no-baseline', '--report', os.path.join(args.out_dir, 'pre_audit_qa.json'),
    ], cwd=ROOT, text=True, capture_output=True)
    if qa.stdout:
        print(qa.stdout)
    if qa.returncode:
        parser.error('pre-audit QA failed; resolve source/alignment/structure errors before semantic audit')

    src = Src()
    allowed = set(parse_spec(args.ayahs.split(','), src)) if args.ayahs.strip() else None
    results = []
    attempt_dir = os.path.join(args.out_dir, 'attempts')
    os.makedirs(attempt_dir, exist_ok=True)
    summary_path = os.path.join(args.out_dir, 'semantic_audit.json')

    for path in sorted(glob.glob(os.path.join(args.annotations_dir, 'surah-*.json'))):
        surah = int(os.path.basename(path)[6:9])
        en_doc = json.load(open(path, encoding='utf-8'))
        bn_path = os.path.join(args.annotations_dir, 'bn', os.path.basename(path))
        bn_doc = json.load(open(bn_path, encoding='utf-8'))
        for ayah, en_entry in sorted(en_doc.get('ayahs', {}).items(), key=lambda item: int(item[0])):
            a = int(ayah)
            if allowed is not None and (surah, a) not in allowed:
                continue
            key = f'{surah}:{a}'
            bn_entry = bn_doc.get('ayahs', {}).get(ayah)
            if bn_entry is None:
                continue  # pre-audit QA will have blocked this case
            user = make_user(src, surah, a, en_entry, bn_entry)
            attempt_id = uuid.uuid4().hex
            started = time.time()
            attempt = {
                'attempt_id': attempt_id,
                'kind': 'semantic_syntactic_audit',
                'ayah': key,
                'model': args.model,
                'temperature': 0,
                'system_prompt': SYSTEM,
                'user_prompt': user,
                'status': 'started',
            }
            try:
                text, payload = call_model(args.model, user, args.max_tokens)
                parsed = parse_json(text)
                issues = validate_issues(parsed, len(chunks(en_entry)))
                local_terms = []
                for i, chunk in enumerate(chunks(en_entry), 1):
                    for problem in terminology_flags(chunk.get('en', ''), None):
                        local_terms.append({'category': 'terminology', 'severity': 'high',
                                            'chunk_indices': [i], 'explanation': problem,
                                            'suggested_action': 'Replace with the Arabic-grounded Islamic term.'})
                for i, chunk in enumerate(chunks(bn_entry), 1):
                    for problem in terminology_flags('', chunk.get('bn', '')):
                        local_terms.append({'category': 'terminology', 'severity': 'high',
                                            'chunk_indices': [i], 'explanation': problem,
                                            'suggested_action': 'Use আল্লাহ / রব / ইলাহ according to the Arabic.'})
                issues.extend(local_terms)
                attempt.update({
                    'duration_seconds': round(time.time() - started, 2),
                    'usage': payload.get('usage'),
                    'raw_model_text': text,
                    'provider_response': payload,
                    'parsed_result': parsed,
                    'status': 'complete',
                })
                result = {'ayah': key, 'model': args.model, 'status': 'complete',
                          'issues': issues, 'attempt_id': attempt_id}
            except Exception as exc:
                attempt.update({'duration_seconds': round(time.time() - started, 2),
                                'error': f'{type(exc).__name__}: {exc}', 'status': 'error'})
                result = {'ayah': key, 'model': args.model, 'status': 'error',
                          'error': str(exc), 'attempt_id': attempt_id}
            write_json(os.path.join(attempt_dir, f'{attempt_id}.json'), attempt)
            results.append(result)
            write_json(summary_path, {
                'model': args.model,
                'annotations_dir': os.path.abspath(args.annotations_dir),
                'modified_annotations': False,
                'note': 'Candidate review only. Model findings require human judgment; no translation or span was edited.',
                'results': results,
            })
            print(f"{key}: {result['status']} — {len(result.get('issues', []))} candidate issue(s)")

    print(f'Wrote optional semantic audit: {summary_path}')
    print('This audit does not change annotations and is not a replacement for scholarly review.')


if __name__ == '__main__':
    main()
