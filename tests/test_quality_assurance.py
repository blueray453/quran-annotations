import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))

import annotate  # noqa: E402
import qa  # noqa: E402
from source_audit import audit_sources  # noqa: E402
from tools.review_flags import syntactic_flags  # noqa: E402
from tools.semantic_audit import validate_issues  # noqa: E402


class QualityAssuranceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = qa.Sources()

    def test_default_model_is_gpt6_luna(self):
        self.assertEqual(annotate.DEFAULT_MODEL, 'openai/gpt-6-luna')

    def test_qa_report_keeps_full_source_audit_metrics(self):
        rep = qa.Report()
        rep.extend_source_report(audit_sources(str(ROOT)))
        result = rep.as_dict()
        self.assertEqual(result['source_audit']['metrics']['source_ayahs'], 6236)
        self.assertEqual(result['source_audit']['summary']['failures'], 0)

    def test_build_refuses_a_stopped_run(self):
        with tempfile.TemporaryDirectory() as temp:
            run_dir = pathlib.Path(temp) / 'partial-run'
            annotation_dir = run_dir / 'annotations'
            annotation_dir.mkdir(parents=True)
            (run_dir / 'run_status.json').write_text(json.dumps({
                'status': 'stopped', 'selected_ayah_count': 10,
                'completed_ayah_count': 8, 'qa_exit_code': 0,
            }), encoding='utf-8')
            result = subprocess.run([
                sys.executable, str(ROOT / 'build.py'),
                '--annotations-dir', str(annotation_dir),
                '--out-dir', str(pathlib.Path(temp) / 'data'),
            ], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('refusing to build from run status', result.stderr)

    def test_model_output_accepts_exact_contiguous_spans(self):
        errors, chunks = annotate.validate([
            {'words': [1, 2], 'en': 'Blessed is', 'bn': 'বরকতময়'},
            {'words': [3], 'en': 'He', 'bn': 'তিনি'},
        ], 3)
        self.assertEqual(errors, [])
        self.assertEqual([chunk['words'] for chunk in chunks], [[1, 2], [3]])

    def test_model_output_rejects_a_word_gap(self):
        errors, _ = annotate.validate([
            {'words': [1], 'en': 'Blessed', 'bn': 'বরকতময়'},
            {'words': [3], 'en': 'He', 'bn': 'তিনি'},
        ], 3)
        self.assertTrue(any('expected 2' in error for error in errors))
        self.assertTrue(any('do not' in error or 'ends at word' in error for error in errors) or errors)

    def test_model_output_rejects_prohibited_terminology(self):
        errors, _ = annotate.validate([
            {'words': [1, 2, 3], 'en': 'God is One', 'bn': 'ঈশ্বর এক'},
        ], 3)
        self.assertTrue(any('prohibited generic religious term' in error for error in errors))
        self.assertTrue(any('prohibited religious term' in error for error in errors))

    def test_source_audit_reports_current_known_exceptions_without_hiding_them(self):
        report = audit_sources(str(ROOT))
        self.assertEqual(report['summary']['failures'], 0)
        self.assertEqual(report['metrics']['source_ayahs'], 6236)
        messages = '\n'.join(line['message'] for line in report['lines'])
        self.assertIn('2:181:4', messages)
        self.assertIn('8:6:5', messages)
        self.assertIn('13:37:9', messages)
        self.assertIn('2:181:15', messages)
        self.assertIn('364 out-of-range segment(s)', messages)
        self.assertIn('195 repeated-word segment(s)', messages)

    def test_bangla_chunk_span_mismatch_is_a_hard_qa_failure(self):
        en_doc = json.loads((ROOT / 'annotations/surah-067.json').read_text(encoding='utf-8'))
        bn_doc = json.loads((ROOT / 'annotations/bn/surah-067.json').read_text(encoding='utf-8'))
        bn_doc['ayahs']['1']['chunks'][0]['words'] = [2]
        rep = qa.Report()
        qa.validate_bangla_doc(rep, 67, bn_doc, en_doc, self.src)
        self.assertGreater(rep.fails, 0)
        self.assertTrue(any('word span' in line['message'] for line in rep.lines if line['level'] == 'FAIL'))

    def test_missing_bangla_ayah_is_a_hard_qa_failure(self):
        en_doc = json.loads((ROOT / 'annotations/surah-067.json').read_text(encoding='utf-8'))
        bn_doc = json.loads((ROOT / 'annotations/bn/surah-067.json').read_text(encoding='utf-8'))
        del bn_doc['ayahs']['1']
        rep = qa.Report()
        qa.validate_bangla_doc(rep, 67, bn_doc, en_doc, self.src)
        self.assertTrue(any('Bangla overlay missing English ayah' in line['message']
                            for line in rep.lines if line['level'] == 'FAIL'))

    def test_review_flags_are_candidates_not_hard_errors(self):
        flags = syntactic_flags([
            {'words': [1], 'en': 'if'},
            {'words': [2], 'en': 'your water becomes'},
        ])
        self.assertTrue(any('standalone dependent/function word' in flag for flag in flags))
        self.assertTrue(any('linking verb' in flag for flag in flags))

    def test_human_review_regression_fixtures_are_source_grounded(self):
        fixture = json.loads((ROOT / 'tests/regression_cases.json').read_text(encoding='utf-8'))
        self.assertGreaterEqual(len(fixture['cases']), 8)
        for case in fixture['cases']:
            surah, ayah = map(int, case['ayah'].split(':'))
            n = self.src.n_words(surah, ayah)
            for word in case['source_words']:
                self.assertGreaterEqual(word, 1)
                self.assertLessEqual(word, n)

    def test_compare_runs_reports_retries_cost_and_qa(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            run_dirs = []
            for name, cost, attempts, qa_failures in (('base', 0.01, 1, 0), ('candidate', 0.02, 2, 1)):
                run = root / name
                (run / 'raw').mkdir(parents=True)
                (run / 'run_status.json').write_text(json.dumps({
                    'status': 'complete', 'model': 'openai/gpt-6-luna',
                }), encoding='utf-8')
                (run / 'raw' / '067-001.json').write_text(json.dumps({
                    'model': 'openai/gpt-6-luna',
                    'chunks': [{'words': [1, 2]}, {'words': [3]}],
                    'attempt_count': attempts,
                    'attempts': [{'usage': {'cost': cost, 'prompt_tokens': 100, 'completion_tokens': 20}}
                                 for _ in range(attempts)],
                }), encoding='utf-8')
                (run / 'qa_report.json').write_text(json.dumps({
                    'summary': {'failures': qa_failures, 'warnings': 2},
                }), encoding='utf-8')
                run_dirs.append(run)
            json_out = root / 'comparison.json'
            subprocess.run([
                sys.executable, str(ROOT / 'tools/compare_runs.py'),
                str(run_dirs[0]), str(run_dirs[1]), '--json-out', str(json_out),
            ], check=True, capture_output=True, text=True)
            rows = json.loads(json_out.read_text(encoding='utf-8'))['runs']
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]['ayahs'], 1)
            self.assertEqual(rows[1]['attempts'], 2)
            self.assertAlmostEqual(rows[1]['cost_usd'], 0.04)
            self.assertEqual(rows[1]['qa_failures'], 1)

    def test_evidence_export_preserves_source_and_alignment(self):
        with tempfile.TemporaryDirectory() as temp:
            out = pathlib.Path(temp) / 'evidence'
            subprocess.run([
                sys.executable, str(ROOT / 'tools/export_evidence.py'),
                '--annotations-dir', str(ROOT / 'annotations'),
                '--out-dir', str(out),
            ], check=True, capture_output=True, text=True)
            manifest = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(manifest['ayah_count'], 30)
            self.assertEqual(manifest['arabic_word_count'], 333)
            self.assertEqual(manifest['chunk_count'], 213)
            self.assertFalse(manifest['raw_model_responses_included'])

    def test_semantic_audit_output_schema_is_checked(self):
        issue = {
            'category': 'meaning_omission',
            'severity': 'high',
            'chunk_indices': [1],
            'explanation': 'A local particle is not represented.',
            'suggested_action': 'Human review.',
        }
        self.assertEqual(validate_issues({'issues': [issue]}, 2), [issue])
        with self.assertRaises(ValueError):
            validate_issues({'issues': [{'category': 'invented', 'severity': 'urgent', 'chunk_indices': [3]}]}, 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
