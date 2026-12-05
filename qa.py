#!/usr/bin/env python3
"""Validate source integrity, annotation structure, and exact English/Bangla alignment.

The source layer is read-only. A complete English annotation must have a Bangla overlay with
exactly the same ayahs, chunk counts, and Arabic source-word spans. Any such mismatch is FAIL.
"""
import argparse
import glob
import json
import os
import re
import sys
from collections import Counter

from annotate import terminology_flags
from source_audit import audit_sources, print_report as print_source_report

ROOT = os.path.dirname(os.path.abspath(__file__))
STATUS_ENUM = {'auto', 'needs_human', 'reviewed'}
SUPPORTED_SCHEMA_CONVENTIONS = {
    ('1.0', '2.2'),
    ('2.0', '3.0'),
    ('2.0', '4.0'),  # bundled prototype compatibility
    ('2.0', '4.3'),  # current convention
}
KNOWN_MISSING_WBW = {('2', '181', '4'), ('8', '6', '5'), ('13', '37', '9')}


def is_bengali(ch):
    return '\u0980' <= ch <= '\u09FF'


def is_arabic_script(ch):
    return ('\u0600' <= ch <= '\u06FF' or '\u0750' <= ch <= '\u077F'
            or '\u08A0' <= ch <= '\u08FF' or '\uFB50' <= ch <= '\uFDFF'
            or '\uFE70' <= ch <= '\uFEFF')


class Report:
    def __init__(self):
        self.lines = []
        self.fails = 0
        self.warns = 0
        self.passes = 0
        self.source_audit = None

    def ok(self, message):
        self.lines.append({'level': 'PASS', 'message': message})
        self.passes += 1

    def fail(self, message):
        self.lines.append({'level': 'FAIL', 'message': message})
        self.fails += 1

    def warn(self, message):
        self.lines.append({'level': 'WARN', 'message': message})
        self.warns += 1

    def info(self, message):
        self.lines.append({'level': 'INFO', 'message': message})

    def extend_source_report(self, source_report):
        self.source_audit = source_report
        for line in source_report['lines']:
            level, message = line['level'], line['message']
            self.lines.append({'level': level, 'message': message})
            if level == 'FAIL':
                self.fails += 1
            elif level == 'WARN':
                self.warns += 1
            elif level == 'PASS':
                self.passes += 1

    def dump(self):
        for line in self.lines:
            print(f"{line['level']:>4}  {line['message']}")
        print(f'\nsummary: {self.fails} FAIL, {self.warns} WARN, {self.passes} PASS')

    def as_dict(self):
        result = {'status': 'failed' if self.fails else ('passed_with_warnings' if self.warns else 'passed'),
                  'summary': {'failures': self.fails, 'warnings': self.warns, 'passes': self.passes},
                  'lines': self.lines}
        if self.source_audit is not None:
            result['source_audit'] = self.source_audit
        return result


def load_json(path):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


class Sources:
    def __init__(self):
        self.indopak = load_json(os.path.join(ROOT, 'sources/text/indopak.json'))
        self.wbw_en = load_json(os.path.join(ROOT, 'sources/wbw/english-wbw-translation.json'))
        self.wbw_bn = load_json(os.path.join(ROOT, 'sources/wbw/bangla-wbw-translation.json'))
        self.translation_en, self.translation_bn = {}, {}
        for path in sorted(glob.glob(os.path.join(ROOT, 'sources/translation', '*.json'))):
            name = os.path.basename(path)
            data = {k: (v.get('t') if isinstance(v, dict) else v) for k, v in load_json(path).items()}
            target = self.translation_bn if ('bn-' in name or '-bn-' in name) else self.translation_en
            target.update(data)
        self.audio = load_json(os.path.join(ROOT, 'sources/audio/ar.alafasy.json'))
        self.maxkey = {}
        self.ayahs_of = {}
        for key in self.indopak:
            s, a, w = key.split(':')
            s_int, a_int, w_int = int(s), int(a), int(w)
            self.maxkey[(s_int, a_int)] = max(self.maxkey.get((s_int, a_int), 0), w_int)
            self.ayahs_of.setdefault(s_int, set()).add(a_int)

    def n_words(self, surah, ayah):
        return self.maxkey[(surah, ayah)] - 1

    def n_ayahs(self, surah):
        return len(self.ayahs_of[int(surah)])

    def words(self, surah, ayah):
        return [self.indopak[f'{surah}:{ayah}:{word}']['text']
                for word in range(1, self.n_words(surah, ayah) + 1)]


def iter_chunks(entry):
    if 'chunks' in entry:
        return entry['chunks']
    return [phrase for clause in entry.get('clauses', []) for phrase in clause.get('phrases', [])]


def validate_span(rep, key, label, words, expected=None, max_word=None):
    if (not isinstance(words, list) or not words
            or not all(isinstance(w, int) and not isinstance(w, bool) for w in words)):
        rep.fail(f'{key} {label}: empty/invalid word positions {words!r}')
        return []
    if words != list(range(words[0], words[-1] + 1)):
        rep.fail(f'{key} {label}: word list is not contiguous/ascending: {words}')
    if expected is not None and words[0] != expected:
        rep.fail(f'{key} {label}: starts at word {words[0]}, expected {expected} (gap/overlap/reorder)')
    if max_word is not None and (words[0] < 1 or words[-1] > max_word):
        rep.fail(f'{key} {label}: span {words[0]}-{words[-1]} is outside source range 1-{max_word}')
    return words


def validate_english_doc(rep, surah, doc, src):
    if doc.get('surah') != surah:
        rep.fail(f'surah {surah}: file header says surah={doc.get("surah")}')
    if doc.get('language') not in (None, 'en'):
        rep.fail(f'surah {surah}: English file language must be "en", got {doc.get("language")!r}')
    schema, convention = doc.get('schema_version'), doc.get('conventions_version')
    if (schema, convention) not in SUPPORTED_SCHEMA_CONVENTIONS:
        rep.fail(f'surah {surah}: unsupported schema/conventions versions {schema}/{convention}')
    if not isinstance(doc.get('provenance'), dict):
        rep.fail(f'surah {surah}: provenance block missing')

    ayah_map = doc.get('ayahs')
    if not isinstance(ayah_map, dict):
        rep.fail(f'surah {surah}: ayahs must be a JSON object')
        return
    try:
        numeric_keys = [int(key) for key in ayah_map]
    except (TypeError, ValueError):
        rep.fail(f'surah {surah}: ayah keys must be numeric strings')
        return
    if len(set(numeric_keys)) != len(numeric_keys):
        rep.fail(f'surah {surah}: duplicate ayah keys after numeric normalization')
    noncanonical = [key for key in ayah_map if str(int(key)) != key]
    if noncanonical:
        rep.fail(f'surah {surah}: ayah keys must use canonical decimal strings; found {noncanonical[:8]}')
    annotated = set(numeric_keys)
    invalid_ayahs = sorted(a for a in annotated if (surah, a) not in src.maxkey)
    for ayah in invalid_ayahs:
        rep.fail(f'{surah}:{ayah}: annotation has no matching source ayah')
    expected_source = src.ayahs_of.get(surah, set())
    missing = sorted(expected_source - annotated)
    if missing:
        rep.warn(f'surah {surah}: {len(missing)}/{len(expected_source)} source ayah(s) not annotated yet '
                 f'(e.g. {missing[:8]}); this is a coverage notice, not an alignment failure')
    else:
        rep.ok(f'surah {surah}: all {len(expected_source)} source ayahs annotated')

    total_words = total_chunks = 0
    size_dist = Counter()
    flat = schema == '2.0'
    provenance = doc.get('provenance') if isinstance(doc.get('provenance'), dict) else {}
    legacy_prototype = provenance.get('generator') == 'prototype-replay'
    for ayah in sorted(annotated):
        if (surah, ayah) not in src.maxkey:
            continue
        key = f'{surah}:{ayah}'
        entry = ayah_map.get(str(ayah), {})
        if not isinstance(entry, dict):
            rep.fail(f'{key}: annotation ayah entry must be an object')
            continue
        if entry.get('status') not in STATUS_ENUM:
            rep.fail(f'{key}: bad status {entry.get("status")!r}')
        n = src.n_words(surah, ayah)
        chunks = iter_chunks(entry)
        if not isinstance(chunks, list) or not chunks:
            rep.fail(f'{key}: no chunks')
            continue
        expected = 1
        covered = []
        for ci, chunk in enumerate(chunks, 1):
            if not isinstance(chunk, dict):
                rep.fail(f'{key} chunk {ci}: chunk must be an object')
                continue
            words = validate_span(rep, key, f'chunk {ci}', chunk.get('words'), expected, n)
            if words:
                expected = words[-1] + 1
                covered.extend(words)
                size_dist[len(words)] += 1
            en = chunk.get('en')
            if not isinstance(en, str) or not en.strip():
                rep.fail(f'{key} chunk {ci}: empty/non-text English fragment')
            else:
                if any(is_arabic_script(ch) or is_bengali(ch) for ch in en):
                    rep.fail(f'{key} chunk {ci}: English fragment contains Arabic/Bengali script')
                for issue in terminology_flags(en, None):
                    rep.fail(f'{key} chunk {ci}: {issue}')
                if re.search(r'["“”‘’]', en):
                    message = f'{key} chunk {ci}: English contains quotation marks; conventions prohibit them'
                    (rep.warn if legacy_prototype else rep.fail)(message)
            if 'bn' in chunk:
                rep.fail(f'{key} chunk {ci}: Bangla slot inside English annotation; Bangla must live in annotations/bn/')
        if covered != list(range(1, n + 1)):
            rep.fail(f'{key}: chunks do not tile source words 1..{n} exactly once in order '
                     f'(covered {len(covered)} positions)')
        total_words += n
        total_chunks += len(chunks)

        missing_gloss = [w for w in range(1, n + 1)
                         if f'{surah}:{ayah}:{w}' not in src.wbw_en
                         and (str(surah), str(ayah), str(w)) not in KNOWN_MISSING_WBW]
        if missing_gloss:
            rep.fail(f'{key}: English WBW source missing unexpected word gloss(es) {missing_gloss}')

        audio = src.audio.get(key)
        if audio:
            audio_positions = sorted({seg[0] for seg in audio.get('segments', [])
                                      if isinstance(seg, list) and len(seg) == 3 and isinstance(seg[0], int)})
            missing_audio = sorted(set(range(1, n + 1)) - set(audio_positions))
            if missing_audio:
                rep.warn(f'{key}: audio source has no segment for real word(s) {missing_audio}')

    if total_chunks:
        large = {words: count for words, count in size_dist.items() if words > 4}
        if large:
            share = sum(large.values()) / total_chunks
            rep.warn(f'surah {surah}: {share:.1%} of chunks exceed 4 words; inspect them rather than splitting mechanically: {large}')

    if surah == 67 and provenance.get('generator') == 'prototype-replay' and not flat:
        rep.warn('surah 67: bundled prototype uses a legacy clause schema; new annotations should use flat chunks[]')
    if surah == 67 and provenance.get('generator') == 'prototype-replay' and flat:
        if (total_words, total_chunks) == (333, 213):
            rep.ok('surah 67 flat prototype replay: 333 words / 213 chunks')
        else:
            rep.fail(f'surah 67 prototype replay count changed: {total_words} words / {total_chunks} chunks (expected 333 / 213)')


def validate_bangla_doc(rep, surah, bn_doc, en_doc, src):
    if en_doc is None:
        rep.fail(f'bn surah {surah}: overlay exists but no matching English annotation file exists')
        return
    if bn_doc.get('surah') != surah:
        rep.fail(f'bn surah {surah}: file header says surah={bn_doc.get("surah")}')
    if bn_doc.get('language') != 'bn':
        rep.fail(f'bn surah {surah}: language must be "bn", got {bn_doc.get("language")!r}')
    bn_version = (bn_doc.get('schema_version'), bn_doc.get('conventions_version'))
    en_version = (en_doc.get('schema_version'), en_doc.get('conventions_version'))
    if bn_version not in SUPPORTED_SCHEMA_CONVENTIONS:
        rep.fail(f'bn surah {surah}: unsupported schema/conventions versions {bn_version}')
    if bn_version != en_version:
        rep.fail(f'bn surah {surah}: schema/conventions version {bn_version} differs from English {en_version}')
    if not isinstance(bn_doc.get('provenance'), dict):
        rep.fail(f'bn surah {surah}: provenance block missing')

    en_ayahs = en_doc.get('ayahs', {})
    bn_ayahs = bn_doc.get('ayahs', {})
    if not isinstance(en_ayahs, dict) or not isinstance(bn_ayahs, dict):
        rep.fail(f'bn surah {surah}: English and Bangla ayahs must be JSON objects')
        return
    try:
        en_numeric, bn_numeric = [int(k) for k in en_ayahs], [int(k) for k in bn_ayahs]
    except (TypeError, ValueError):
        rep.fail(f'bn surah {surah}: ayah keys must be numeric strings')
        return
    if len(set(bn_numeric)) != len(bn_numeric):
        rep.fail(f'bn surah {surah}: duplicate Bangla ayah keys after numeric normalization')
    bn_noncanonical = [key for key in bn_ayahs if str(int(key)) != key]
    if bn_noncanonical:
        rep.fail(f'bn surah {surah}: Bangla ayah keys must use canonical decimal strings; found {bn_noncanonical[:8]}')
    en_keys, bn_keys = set(en_numeric), set(bn_numeric)
    en_provenance = en_doc.get('provenance') if isinstance(en_doc.get('provenance'), dict) else {}
    legacy_prototype = en_provenance.get('generator') == 'prototype-replay'
    extra, missing = sorted(bn_keys - en_keys), sorted(en_keys - bn_keys)
    if extra:
        rep.fail(f'bn surah {surah}: overlay ayahs {extra} are absent from English annotation')
    if missing:
        rep.fail(f'bn surah {surah}: Bangla overlay missing English ayah(s) {missing}; this is an alignment failure')

    compared = 0
    for ayah in sorted(en_keys & bn_keys):
        key = f'{surah}:{ayah}'
        en_entry, bn_entry = en_ayahs.get(str(ayah), {}), bn_ayahs.get(str(ayah), {})
        if not isinstance(en_entry, dict) or not isinstance(bn_entry, dict):
            rep.fail(f'{key}: English/Bangla ayah entry must be an object')
            continue
        if bn_entry.get('status') not in STATUS_ENUM:
            rep.fail(f'bn {key}: bad status {bn_entry.get("status")!r}')
        en_chunks, bn_chunks = iter_chunks(en_entry), iter_chunks(bn_entry)
        if len(bn_chunks) != len(en_chunks):
            rep.fail(f'bn {key}: {len(bn_chunks)} chunks vs {len(en_chunks)} in English; chunk boundaries must be identical')
        for i in range(max(len(en_chunks), len(bn_chunks))):
            if i >= len(en_chunks) or i >= len(bn_chunks):
                continue
            en_chunk, bn_chunk = en_chunks[i], bn_chunks[i]
            if not isinstance(en_chunk, dict) or not isinstance(bn_chunk, dict):
                rep.fail(f'bn {key} chunk {i + 1}: chunk must be an object in both overlays')
                continue
            if bn_chunk.get('words') != en_chunk.get('words'):
                rep.fail(f'bn {key} chunk {i + 1}: word span {bn_chunk.get("words")} differs from English {en_chunk.get("words")}')
            if 'en' in bn_chunk:
                rep.fail(f'bn {key} chunk {i + 1}: English content leaked into Bangla overlay')
            fragment = bn_chunk.get('bn')
            if not isinstance(fragment, str) or not fragment.strip():
                rep.fail(f'bn {key} chunk {i + 1}: empty/non-text Bangla fragment')
                continue
            if not any(is_bengali(ch) for ch in fragment):
                rep.fail(f'bn {key} chunk {i + 1}: no Bengali script in {fragment!r}')
            if any(is_arabic_script(ch) for ch in fragment):
                rep.fail(f'bn {key} chunk {i + 1}: Arabic script in Bangla fragment {fragment!r}')
            for issue in terminology_flags('', fragment):
                rep.fail(f'bn {key} chunk {i + 1}: {issue}')
            if any(ch.isascii() and ch.isalpha() for ch in fragment):
                rep.fail(f'bn {key} chunk {i + 1}: ASCII letters in Bangla fragment; conventions require Bangla script only: {fragment!r}')
            if re.search(r'["“”‘’]', fragment):
                message = f'bn {key} chunk {i + 1}: Bangla contains quotation marks; conventions prohibit them'
                (rep.warn if legacy_prototype else rep.fail)(message)
        compared += 1

    if compared:
        rep.ok(f'bn surah {surah}: checked {compared} paired ayah(s) for exact chunk-span identity')

    # Source gaps are reported centrally by source_audit.py. The per-file check still reports
    # unexpected missing glosses if this annotation uses an unlisted source position.
    for ayah in sorted(en_keys & bn_keys):
        n = src.n_words(surah, ayah)
        missing = [w for w in range(1, n + 1)
                   if f'{surah}:{ayah}:{w}' not in src.wbw_bn
                   and (str(surah), str(ayah), str(w)) not in KNOWN_MISSING_WBW]
        if missing:
            rep.fail(f'bn {surah}:{ayah}: Bangla WBW source missing unexpected word gloss(es) {missing}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--surah', type=int, action='append', help='only these surahs (repeatable)')
    parser.add_argument('--annotations-dir', default=os.path.join(ROOT, 'annotations'))
    parser.add_argument('--no-baseline', action='store_true', help='reserved for compatibility; no fixed baseline is required')
    parser.add_argument('--sources-only', action='store_true', help='validate pinned source files without reading annotations')
    parser.add_argument('--report', help='write the complete QA report as JSON')
    args = parser.parse_args()

    rep = Report()
    source_report = audit_sources(ROOT)
    rep.extend_source_report(source_report)
    if not args.sources_only:
        src = Sources()
        annotation_dir = os.path.abspath(args.annotations_dir)
        en_paths = sorted(glob.glob(os.path.join(annotation_dir, 'surah-*.json')))
        if args.surah:
            en_paths = [p for p in en_paths if int(os.path.basename(p)[6:9]) in args.surah]
        if not en_paths:
            rep.fail(f'no surah-*.json files found in {annotation_dir}')

        english_docs = {}
        for path in en_paths:
            surah = int(os.path.basename(path)[6:9])
            try:
                doc = load_json(path)
            except Exception as exc:
                rep.fail(f'{path}: cannot parse JSON: {exc}')
                continue
            if not isinstance(doc, dict):
                rep.fail(f'{path}: annotation document root must be a JSON object')
                continue
            english_docs[surah] = doc
            validate_english_doc(rep, surah, doc, src)

        bn_dir = os.path.join(annotation_dir, 'bn')
        for surah, en_doc in sorted(english_docs.items()):
            bn_path = os.path.join(bn_dir, f'surah-{surah:03d}.json')
            if not os.path.isfile(bn_path):
                rep.fail(f'surah {surah}: Bangla overlay file is missing: {bn_path}')
                continue
            try:
                bn_doc = load_json(bn_path)
            except Exception as exc:
                rep.fail(f'{bn_path}: cannot parse JSON: {exc}')
                continue
            if not isinstance(bn_doc, dict):
                rep.fail(f'{bn_path}: annotation document root must be a JSON object')
                continue
            validate_bangla_doc(rep, surah, bn_doc, en_doc, src)

        en_surahs = set(english_docs)
        for path in sorted(glob.glob(os.path.join(bn_dir, 'surah-*.json'))):
            surah = int(os.path.basename(path)[6:9])
            if args.surah and surah not in args.surah:
                continue
            if surah not in en_surahs:
                rep.fail(f'Bangla overlay {path} has no matching English annotation file')

        rep.info('Structural Arabic-word tiling and English/Bangla span identity are hard QA rules. '
                 'Semantic translation accuracy and nuanced syntactic quality require review; they are not inferred from word overlap.')

    result = rep.as_dict()
    rep.dump()
    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        with open(args.report, 'w', encoding='utf-8') as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
    sys.exit(1 if rep.fails else 0)


if __name__ == '__main__':
    main()
