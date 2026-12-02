import sys
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from guard_cemaden_probe import decide, START, DEADLINE, MARKER_NAME, ORIGINAL_HEAD, PROBE_STEP


def payload(field, rows):
    return {'total_count': len(rows), field: rows}


class ProbeGuardTests(unittest.TestCase):
    def test_first_reservation_and_deadline(self):
        read = Mock(side_effect=[payload('artifacts', []), payload('workflow_runs', [])])
        self.assertEqual(decide(START, read), (True, 'no_previous_attempt'))
        self.assertEqual(read.call_count, 2)
        read.reset_mock()
        self.assertFalse(decide(DEADLINE, read)[0])
        self.assertFalse(decide(START-timedelta(seconds=1), read)[0])
        read.assert_not_called()

    def test_marker_consumes_attempt_even_if_probe_failed(self):
        read = Mock(return_value=payload('artifacts', [{'name': MARKER_NAME, 'expired': False}]))
        self.assertEqual(decide(START, read), (False, 'attempt_already_reserved'))
        read.assert_called_once()

    def test_original_push_attempt_and_skipped_step(self):
        old = {'id': 123, 'head_sha': ORIGINAL_HEAD, 'event': 'push', 'status': 'completed'}
        for result in ('success', 'failure', 'cancelled', None, 'skipped'):
            read = Mock(side_effect=[payload('artifacts', []), payload('workflow_runs', [old]),
                payload('jobs', [{'name':'audit','steps':[{'name': PROBE_STEP, 'conclusion': result}]}])])
            self.assertEqual(decide(START, read)[0], result == 'skipped')

    def test_incomplete_or_unavailable_metadata_fails_closed(self):
        for result in ({'total_count': 101, 'artifacts': []}, {'artifacts': []}, None,
                       OSError('network')):
            read = Mock(side_effect=[result])
            self.assertEqual(decide(START, read), (False, 'actions_metadata_unverified'))

    def test_pending_original_push_is_not_raced(self):
        old = {'id': 123, 'head_sha': ORIGINAL_HEAD, 'event': 'push', 'status':'in_progress'}
        read = Mock(side_effect=[payload('artifacts', []), payload('workflow_runs', [old])])
        self.assertEqual(decide(START, read), (False, 'original_push_not_finished'))

    def test_workflow_reserves_before_provider_call(self):
        text = (Path(__file__).resolve().parents[1]/'.github/workflows/pages.yml').read_text()
        self.assertIn('actions: read', text)
        self.assertIn('steps.probe_marker.outcome == \'success\'', text)
        self.assertIn('name: '+MARKER_NAME, text)
        self.assertIn('retention-days: 7', text)
        self.assertLess(text.index('id: probe_marker'), text.index('name: '+PROBE_STEP))


if __name__ == '__main__':
    unittest.main()
