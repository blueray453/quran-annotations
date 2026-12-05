#!/usr/bin/env python3
"""Read-only integrity and consistency audit for every pinned source family.

No source file is modified. Expected source quirks are reported explicitly as WARN/INFO;
unexpected structural or integrity problems are FAIL.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sqlite3
import zipfile
from collections import defaultdict

KNOWN_MISSING_WBW = {
    '2:181:4',
    '8:6:5',
    '13:37:9',
}


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def _read_lock(path: str):
    """Read the deliberately small YAML subset used by sources.lock.yaml."""
    families, current = [], None
    with open(path, encoding='utf-8') as fh:
        for raw in fh:
            line = raw.rstrip('\n')
            if line.startswith('  - id: '):
                current = {'id': line[len('  - id: '):], 'files': [], 'license': None}
                families.append(current)
            elif line.startswith('    license: ') and current is not None:
                current['license'] = line[len('    license: '):].strip().strip('"\'')
            elif line.startswith('      - path: ') and current is not None:
                current['files'].append({'path': line[len('      - path: '):], 'sha256': None})
            elif line.startswith('        sha256: ') and current is not None and current['files']:
                current['files'][-1]['sha256'] = line[len('        sha256: '):].strip()
    return families


def _load_json(path):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def _arabic_digits_to_ascii(value: str) -> str:
    trans = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')
    return value.translate(trans)


def _format_check(path: str, rel: str):
    """Validate that the locked source file is also readable as its declared file type."""
    suffix = os.path.splitext(path)[1].lower()
    if suffix == '.json':
        value = _load_json(path)
        if not isinstance(value, (dict, list)):
            raise ValueError('JSON top level must be an object or array')
        return f'valid JSON ({len(value)} top-level entries)'
    if suffix == '.db':
        conn = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
        try:
            result = conn.execute('PRAGMA integrity_check').fetchone()
            if not result or result[0] != 'ok':
                raise ValueError(f'SQLite integrity_check: {result!r}')
            tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            if not tables:
                raise ValueError('SQLite database contains no tables')
            return f'SQLite integrity ok ({len(tables)} tables)'
        finally:
            conn.close()
    if suffix == '.xlsx':
        with zipfile.ZipFile(path) as archive:
            bad = archive.testzip()
            if bad:
                raise ValueError(f'corrupt XLSX member: {bad}')
            names = set(archive.namelist())
            if '[Content_Types].xml' not in names or 'xl/workbook.xml' not in names:
                raise ValueError('not a valid XLSX workbook container')
        return 'valid XLSX container'
    if suffix in ('.csv', '.tsv'):
        with open(path, 'rb') as fh:
            prefix = fh.read(4)
        encoding = 'utf-16' if prefix.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
        delimiter = '\t' if suffix == '.tsv' else None
        with open(path, encoding=encoding, newline='') as fh:
            if delimiter is None:
                sample = fh.read(4096)
                fh.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample, delimiters=',\t;')
                    delimiter = dialect.delimiter
                except csv.Error:
                    delimiter = ','
            reader = csv.reader(fh, delimiter=delimiter, quoting=csv.QUOTE_NONE if suffix == '.tsv' else csv.QUOTE_MINIMAL)
            rows = [row for row in reader if row]
        if len(rows) < 2:
            raise ValueError('delimited source has fewer than two non-empty rows')
        width = len(rows[0])
        malformed = [i + 1 for i, row in enumerate(rows[1:], 1) if len(row) != width]
        if malformed:
            raise ValueError(f'{len(malformed)} row(s) have inconsistent column count; first row {malformed[0] + 1}')
        return f'valid delimited file ({len(rows) - 1} data rows, {width} columns)'
    return f'format check not defined for {suffix or "extensionless"} file'


def audit_sources(root: str):
    """Return a serialisable report with every detected source issue visible."""
    root = os.path.abspath(root)
    lines = []
    failures = warnings = passes = 0
    metrics = {}

    def add(level, message):
        nonlocal failures, warnings, passes
        lines.append({'level': level, 'message': message})
        if level == 'FAIL':
            failures += 1
        elif level == 'WARN':
            warnings += 1
        elif level == 'PASS':
            passes += 1

    lock_path = os.path.join(root, 'sources.lock.yaml')
    if not os.path.isfile(lock_path):
        add('FAIL', 'sources.lock.yaml is missing')
        return {'status': 'failed', 'summary': {'failures': failures, 'warnings': warnings, 'passes': passes},
                'metrics': metrics, 'lines': lines}

    try:
        families = _read_lock(lock_path)
    except Exception as exc:
        add('FAIL', f'cannot parse sources.lock.yaml: {exc}')
        return {'status': 'failed', 'summary': {'failures': failures, 'warnings': warnings, 'passes': passes},
                'metrics': metrics, 'lines': lines}

    locked = {}
    pending_licenses = []
    for family in families:
        if family.get('license') not in ('verified', 'verified-compatible', 'public-domain'):
            pending_licenses.append(family['id'])
        for item in family['files']:
            rel = item['path']
            if rel in locked:
                add('FAIL', f'sources.lock.yaml lists {rel} more than once')
            locked[rel] = item['sha256']

    if not locked:
        add('FAIL', 'sources.lock.yaml has no pinned source files')

    hash_failures = []
    format_failures = []
    for rel, expected in sorted(locked.items()):
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            hash_failures.append(f'{rel} (missing)')
            continue
        if not expected or not re.fullmatch(r'[0-9a-f]{64}', expected):
            hash_failures.append(f'{rel} (invalid/missing SHA-256 in lock)')
        elif _sha256(path) != expected:
            hash_failures.append(f'{rel} (SHA-256 mismatch)')
        try:
            detail = _format_check(path, rel)
            add('PASS', f'source format {rel}: {detail}')
        except Exception as exc:
            format_failures.append(f'{rel}: {exc}')

    if hash_failures:
        for issue in hash_failures:
            add('FAIL', f'source integrity: {issue}')
    else:
        add('PASS', f'source integrity: all {len(locked)} pinned files match SHA-256')
    for issue in format_failures:
        add('FAIL', f'source format: {issue}')
    if pending_licenses:
        add('WARN', 'source redistribution/licensing status is not verified for: ' + ', '.join(pending_licenses))

    # The checks below provide domain-specific consistency diagnostics. If the core Quran text
    # cannot be read, stop these checks but retain the integrity/format findings above.
    try:
        text_path = os.path.join(root, 'sources/text/indopak.json')
        indopak = _load_json(text_path)
        groups = defaultdict(dict)
        text_issues = []
        for key, value in indopak.items():
            try:
                s, a, w = map(int, key.split(':'))
            except Exception:
                text_issues.append(f'invalid Quran text key {key!r}')
                continue
            if not isinstance(value, dict):
                text_issues.append(f'{key}: text record is not an object')
                continue
            if (str(value.get('surah')) != str(s) or str(value.get('ayah')) != str(a)
                    or str(value.get('word')) != str(w) or value.get('location') != key):
                text_issues.append(f'{key}: key disagrees with surah/ayah/word/location metadata')
            token = value.get('text')
            if not isinstance(token, str) or not token.strip():
                text_issues.append(f'{key}: empty/missing source text')
            groups[(s, a)][w] = token if isinstance(token, str) else ''

        source_ayahs = set(groups)
        if len(source_ayahs) != 6236:
            text_issues.append(f'expected 6,236 source ayahs, found {len(source_ayahs)}')
        if {s for s, _ in source_ayahs} != set(range(1, 115)):
            text_issues.append('source text does not cover all surah numbers 1–114')
        word_count = marker_count = 0
        for (s, a), positions in sorted(groups.items()):
            ordered = sorted(positions)
            if not ordered or ordered != list(range(1, max(ordered) + 1)):
                text_issues.append(f'{s}:{a}: source positions are not contiguous from 1')
                continue
            marker_no = max(ordered)
            marker = positions[marker_no]
            numeral = re.sub(r'[^0-9٠-٩۰-۹]', '', marker)
            if not numeral:
                text_issues.append(f'{s}:{a}: final source entry is not an ayah-number marker')
            else:
                try:
                    if int(_arabic_digits_to_ascii(numeral)) != a:
                        text_issues.append(f'{s}:{a}: ayah marker text {marker!r} does not match ayah number')
                except ValueError:
                    text_issues.append(f'{s}:{a}: unparseable ayah marker {marker!r}')
            marker_count += 1
            word_count += marker_no - 1
        metrics.update({'source_ayahs': len(source_ayahs), 'source_words': word_count,
                        'source_ayah_markers': marker_count, 'source_text_records': len(indopak)})
        if text_issues:
            for issue in text_issues:
                add('FAIL', f'Quran text source: {issue}')
        else:
            add('PASS', f'Quran text source: {len(source_ayahs)} ayahs, {word_count} real words, '
                         f'{marker_count} valid ayah-number markers; keys and metadata agree')

        real_word_keys = {f'{s}:{a}:{w}' for (s, a), positions in groups.items()
                          for w in range(1, max(positions))}
        marker_keys = {f'{s}:{a}:{max(positions)}' for (s, a), positions in groups.items()}

        for lang, filename, digit_pattern in (
                ('English', 'sources/wbw/english-wbw-translation.json', re.compile(r'^\(\d+\)$')),
                ('Bangla', 'sources/wbw/bangla-wbw-translation.json', re.compile(r'^\([০-৯]+\)$'))):
            try:
                gloss = _load_json(os.path.join(root, filename))
                missing = sorted(real_word_keys - set(gloss), key=lambda x: tuple(map(int, x.split(':'))))
                unexpected_missing = [key for key in missing if key not in KNOWN_MISSING_WBW]
                known_missing = [key for key in missing if key in KNOWN_MISSING_WBW]
                extras = set(gloss) - real_word_keys - marker_keys
                bad_values = [key for key, value in gloss.items()
                              if key in real_word_keys and (not isinstance(value, str) or not value.strip())]
                if unexpected_missing:
                    for key in unexpected_missing:
                        add('FAIL', f'{lang} WBW source: missing unlisted gloss {key}')
                if known_missing:
                    add('WARN', f'{lang} WBW source: known missing glosses are still absent: '
                                + ', '.join(known_missing))
                if extras:
                    add('FAIL', f'{lang} WBW source: {len(extras)} key(s) do not match a real word or ayah marker '
                                f'(examples: {sorted(extras)[:5]})')
                if bad_values:
                    add('FAIL', f'{lang} WBW source: blank/non-text gloss values at {bad_values[:10]}')
                marker_values = [value for key, value in gloss.items() if key in marker_keys]
                malformed_markers = [value for value in marker_values if not digit_pattern.fullmatch(str(value).strip())]
                if malformed_markers:
                    add('WARN', f'{lang} WBW source: {len(malformed_markers)} ayah-number marker glosses have an unexpected format')
                expected_markers = len(marker_keys)
                present_markers = len(set(gloss) & marker_keys)
                if present_markers != expected_markers:
                    missing_marker_keys = sorted(marker_keys - set(gloss), key=lambda x: tuple(map(int, x.split(':'))))
                    add('WARN', f'{lang} WBW source: {expected_markers - present_markers} ayah-number marker gloss entries missing: ' +
                                ', '.join(missing_marker_keys))
                metrics[f'wbw_{lang.lower()}_entries'] = len(gloss)
                metrics[f'wbw_{lang.lower()}_known_missing'] = known_missing
                add('PASS' if not unexpected_missing and not extras and not bad_values else 'INFO',
                    f'{lang} WBW source: {len(real_word_keys) - len(missing)}/{len(real_word_keys)} real-word glosses present; '
                    f'{present_markers}/{expected_markers} ayah-number markers present')
            except Exception as exc:
                add('FAIL', f'{lang} WBW source could not be audited: {exc}')

        # Translation completeness is checked separately by language. The Surah 67 English
        # extract deliberately duplicates a subset of the full English translation.
        translations = {'en': {}, 'bn': {}}
        translation_sources = {'en': [], 'bn': []}
        trans_dir = os.path.join(root, 'sources/translation')
        for name in sorted(os.listdir(trans_dir)):
            if not name.endswith('.json'):
                continue
            is_bn = 'bn-' in name or '-bn-' in name
            lang = 'bn' if is_bn else 'en'
            values = _load_json(os.path.join(trans_dir, name))
            translation_sources[lang].append(name)
            for key, value in values.items():
                if key not in {f'{s}:{a}' for s, a in source_ayahs}:
                    add('FAIL', f'translation source {name}: unknown ayah key {key}')
                    continue
                value = value.get('t') if isinstance(value, dict) else value
                if not isinstance(value, str) or not value.strip():
                    add('FAIL', f'translation source {name}: empty/non-text translation at {key}')
                    continue
                previous = translations[lang].get(key)
                if previous is not None and previous != value:
                    add('FAIL', f'{lang} translation sources disagree at {key} (including {name})')
                translations[lang][key] = value
        expected_ayah_keys = {f'{s}:{a}' for s, a in source_ayahs}
        for lang in ('en', 'bn'):
            missing = expected_ayah_keys - set(translations[lang])
            if missing:
                add('FAIL', f'{lang} reference translation sources: {len(missing)} source ayah(s) missing '
                            f'(examples: {sorted(missing)[:8]})')
            else:
                add('PASS', f'{lang} reference translations cover all {len(expected_ayah_keys)} source ayahs '
                             f'({", ".join(translation_sources[lang])})')

        # Audio coverage is complete but the source contains 364 extra segment records. The
        # build layer has a documented fallback that maps/merges these; expose every affected ayah.
        audio_path = os.path.join(root, 'sources/audio/ar.alafasy.json')
        audio = _load_json(audio_path)
        missing_audio_ayahs = expected_ayah_keys - set(audio)
        extra_audio_ayahs = set(audio) - expected_ayah_keys
        if missing_audio_ayahs:
            add('FAIL', f'audio source: {len(missing_audio_ayahs)} ayah timing records missing '
                        f'(examples: {sorted(missing_audio_ayahs)[:8]})')
        if extra_audio_ayahs:
            add('FAIL', f'audio source: {len(extra_audio_ayahs)} unknown ayah timing records '
                        f'(examples: {sorted(extra_audio_ayahs)[:8]})')
        extra_segments, duplicate_segments, missing_word_slots, malformed_segments = 0, 0, 0, []
        extra_by_ayah = []
        duplicate_by_ayah = []
        for key, item in audio.items():
            if key not in expected_ayah_keys:
                continue
            s, a = map(int, key.split(':'))
            if item.get('surah_number') != s or item.get('ayah_number') != a:
                malformed_segments.append(f'{key}: surah_number/ayah_number metadata mismatch')
            segments = item.get('segments')
            if not isinstance(segments, list):
                malformed_segments.append(f'{key}: segments is not an array')
                continue
            n = max(groups[(s, a)]) - 1
            positions, extra_this = [], 0
            for index, segment in enumerate(segments, 1):
                if (not isinstance(segment, list) or len(segment) != 3
                        or not all(isinstance(x, int) for x in segment)):
                    malformed_segments.append(f'{key}: segment {index} is not [word,start_ms,end_ms] integers')
                    continue
                word, start, end = segment
                if start < 0 or end < start:
                    malformed_segments.append(f'{key}: segment {index} has invalid timing {segment}')
                if word < 1:
                    malformed_segments.append(f'{key}: segment {index} has invalid word number {word}')
                elif word > n:
                    extra_segments += 1
                    extra_this += 1
                else:
                    positions.append(word)
            duplicates = len(positions) - len(set(positions))
            if duplicates:
                duplicate_segments += duplicates
                duplicate_by_ayah.append((key, duplicates))
            missing = set(range(1, n + 1)) - set(positions)
            missing_word_slots += len(missing)
            if extra_this:
                extra_by_ayah.append((key, extra_this))
        for issue in malformed_segments:
            add('FAIL', f'audio source: {issue}')
        if missing_word_slots:
            add('FAIL', f'audio source: {missing_word_slots} real word timing slot(s) are missing')
        if extra_segments or duplicate_segments:
            metrics['audio_out_of_range_by_ayah'] = [{'ayah': key, 'count': count} for key, count in extra_by_ayah]
            metrics['audio_duplicate_by_ayah'] = [{'ayah': key, 'count': count} for key, count in duplicate_by_ayah]
            detail = []
            if extra_segments:
                preview = ', '.join(f'{key} (+{count})' for key, count in extra_by_ayah[:12])
                detail.append(f'{extra_segments} out-of-range segment(s) in {len(extra_by_ayah)} ayahs; first 12: {preview}')
            if duplicate_segments:
                preview = ', '.join(f'{key} (+{count})' for key, count in duplicate_by_ayah[:12])
                detail.append(f'{duplicate_segments} repeated-word segment(s) in {len(duplicate_by_ayah)} ayahs; first 12: {preview}')
            add('WARN', 'audio source: extra timing records are present; build.py reports how each is merged, mapped, or left unmapped. Full affected-ayah lists are in the QA JSON metrics. ' + ' | '.join(detail))
        else:
            add('PASS', 'audio source: all segment positions map uniquely to real word positions')
        metrics.update({'audio_ayahs': len(audio), 'audio_extra_segments': extra_segments,
                        'audio_duplicate_word_segments': duplicate_segments,
                        'audio_ayahs_with_extra_segments': len(extra_by_ayah),
                        'audio_ayahs_with_duplicate_segments': len(duplicate_by_ayah),
                        'audio_missing_word_slots': missing_word_slots})

        # The hand-edited Al-Mulk prototype is a source dependency and must tile each ayah.
        spec = _load_json(os.path.join(root, 'sources/reference/mulk_spec.json'))
        if spec.get('surah') != 67 or not isinstance(spec.get('ayahs'), dict) or len(spec['ayahs']) != 30:
            add('FAIL', 'Al-Mulk reference source: expected surah 67 with 30 ayahs')
        else:
            spec_issues = []
            for ayah, clauses in spec['ayahs'].items():
                try:
                    a = int(ayah)
                    expected = 1
                    for ci, clause in enumerate(clauses, 1):
                        for pi, phrase in enumerate(clause, 1):
                            if not isinstance(phrase, list) or len(phrase) != 4:
                                spec_issues.append(f'67:{a} clause {ci} phrase {pi}: malformed 4-field record')
                                continue
                            lo, hi, en, bn = phrase
                            if lo != expected or hi < lo:
                                spec_issues.append(f'67:{a} clause {ci} phrase {pi}: expected start {expected}, got {lo}-{hi}')
                            expected = hi + 1
                            if not isinstance(en, str) or not en.strip() or not isinstance(bn, str) or not bn.strip():
                                spec_issues.append(f'67:{a} clause {ci} phrase {pi}: empty English/Bangla text')
                    if expected != max(groups[(67, a)]) :
                        spec_issues.append(f'67:{a}: prototype ends at word {expected - 1}; source real-word count is {max(groups[(67, a)]) - 1}')
                except Exception as exc:
                    spec_issues.append(f'67:{ayah}: {exc}')
            if spec_issues:
                for issue in spec_issues:
                    add('FAIL', f'Al-Mulk reference source: {issue}')
            else:
                add('PASS', 'Al-Mulk reference source: all 30 ayahs tile their source word positions')
    except Exception as exc:
        add('FAIL', f'source cross-check could not complete: {type(exc).__name__}: {exc}')

    # Report data files that are inside sources/ but not pinned, excluding explanatory docs.
    data_extensions = {'.json', '.db', '.xlsx', '.csv', '.tsv'}
    unpinned = []
    sources_dir = os.path.join(root, 'sources')
    for directory, _, files in os.walk(sources_dir):
        for name in files:
            full = os.path.join(directory, name)
            rel = os.path.relpath(full, root).replace(os.sep, '/')
            if os.path.splitext(name)[1].lower() in data_extensions and rel not in locked:
                unpinned.append(rel)
    if unpinned:
        add('WARN', 'source data file(s) are present but not pinned in sources.lock.yaml: ' + ', '.join(sorted(unpinned)))

    status = 'failed' if failures else ('passed_with_warnings' if warnings else 'passed')
    return {'status': status, 'summary': {'failures': failures, 'warnings': warnings, 'passes': passes},
            'metrics': metrics, 'lines': lines}


def print_report(report):
    for line in report['lines']:
        print(f"{line['level']:>4}  {line['message']}")
    summary = report['summary']
    print(f"\nsource summary: {summary['failures']} FAIL, {summary['warnings']} WARN, {summary['passes']} PASS")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', help='optional JSON report path')
    args = parser.parse_args()
    result = audit_sources(os.path.dirname(os.path.abspath(__file__)))
    print_report(result)
    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        with open(args.report, 'w', encoding='utf-8') as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
    raise SystemExit(1 if result['summary']['failures'] else 0)
