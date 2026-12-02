import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from observatorio.data_budget import inspect, RECOVERY_LIMITS


class DataBudgetTests(unittest.TestCase):
    def test_counts_nested_files_and_warns_at_eighty_percent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'places').mkdir()
            (root/'places'/'araquari.json').write_bytes(b'{}')
            with (root/'latest.json').open('wb') as f:
                f.truncate(int(RECOVERY_LIMITS['latest.json']*.8))
            result=inspect(root)
            self.assertEqual(result['files'],2)
            self.assertEqual(result['total_bytes'],640002)
            self.assertEqual(result['near_limit'],['latest.json'])

    def test_state_over_recovery_limit_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with (root/'history.json').open('wb') as f:
                f.truncate(RECOVERY_LIMITS['history.json']+1)
            with self.assertRaisesRegex(ValueError,'recovery budget'):
                inspect(root)

    def test_total_and_file_count_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for i in range(3):
                (root/f'{i}.json').write_bytes(b'{}')
            with patch('observatorio.data_budget.MAX_JSON_FILES',2):
                with self.assertRaisesRegex(ValueError,'file count'):
                    inspect(root)
            with patch('observatorio.data_budget.MAX_DATA_BYTES',5):
                with self.assertRaisesRegex(ValueError,'total budget'):
                    inspect(root)

    def test_non_json_and_symlink_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            file=root/'bad.txt';file.write_text('x')
            with self.assertRaisesRegex(ValueError,'non-JSON'):
                inspect(root)
            file.unlink()
            (root/'alias.json').symlink_to(root/'missing.json')
            with self.assertRaisesRegex(ValueError,'symbolic link'):
                inspect(root)


if __name__=='__main__':
    unittest.main()
