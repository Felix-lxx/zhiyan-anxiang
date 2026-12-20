"""Run with python -m unittest discover -s scripts -p test_verify_review.py."""
import copy
import hashlib
import json
import unittest

from verify_review import verify


def fingerprint(runs):
    payload = {'version': 1, 'community': '演示区', 'runs': [
        {key: value for key, value in run.items() if key not in ('review', 'analysis') and
         (key != 'evacuation' or value is not None)} for run in runs]}
    data = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(data.encode()).hexdigest()


def fixture(count=1):
    runs = []
    for index in range(count):
        run = {'drill_id': str(index), 'event_sequence': 2, 'elapsed': 4, 'evacuation': None,
               'events': [{'sequence': 1, 'seconds': 0, 'kind': 'drill.created'},
                          {'sequence': 2, 'seconds': 2, 'kind': 'patrol.sampled'}],
               'patrol': {'samples': [{'sequence': 2, 'seconds': 2}]}}
        run['analysis'] = {'status': 'ready', 'source_sequence': 2, 'basis_sha256': fingerprint([run]),
                           'facts': {'F01': {}}, 'review': {'findings': [{'evidence': ['F01']}]}}
        runs.append(run)
    digest = fingerprint(runs)
    return {'runs': runs, 'community': '演示区', 'schema_version': 1, 'evidence_sha256': digest,
            'report_id': 'ZA-' + digest[:16].upper()}


class VerifyTest(unittest.TestCase):
    def test_single_and_group(self):
        for n in (1, 3):
            data = fixture(n)
            old = copy.deepcopy(data)
            verify(data, require_ai=True)
            self.assertEqual(data, old)

    def test_pending_is_explicit(self):
        data = fixture()
        data['runs'][0]['analysis'] = {'status': 'pending'}
        verify(data)
        with self.assertRaisesRegex(ValueError, '就绪'):
            verify(data, require_ai=True)

    def test_evidence_and_reference(self):
        data = fixture()
        data['runs'][0]['elapsed'] = 6
        with self.assertRaisesRegex(ValueError, '摘要'):
            verify(data)
        data = fixture()
        data['report_id'] = 'ZA-test'
        with self.assertRaisesRegex(ValueError, '编号'):
            verify(data)

    def test_model_binding(self):
        for key, value in [('source_sequence', 3), ('basis_sha256', 'x'), ('facts', {}), ('review', {})]:
            data = fixture(2)
            data['runs'][1]['analysis'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(data)

    def test_recomputed_hash_does_not_mask_inconsistent_events(self):
        for key, value in [('sequence', 1), ('seconds', 1), ('kind', 'drill.ended')]:
            data = fixture()
            run = data['runs'][0]
            run['events'][1][key] = value
            digest = fingerprint([run])
            data['evidence_sha256'] = run['analysis']['basis_sha256'] = digest
            data['report_id'] = 'ZA-' + digest[:16].upper()
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(data)


if __name__ == '__main__':
    unittest.main()
