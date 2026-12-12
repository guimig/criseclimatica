"""Unit coverage for evidence modes, failure handling and no-file cases."""
import os
import struct
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import ui_evidence as evidence


class UiEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        output = patch.object(evidence, "OUTPUT", self.root)
        output.start()
        self.addCleanup(output.stop)
        self.page = Mock()
        self.page.is_closed.return_value = False

    def test_diagnostic_success_has_no_capture(self):
        with patch.dict(os.environ, {"UI_EVIDENCE_MODE": "diagnostic"}):
            evidence.capture(self.page, path=str(self.root / "normal.png"), full_page=True)
        self.page.screenshot.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_manual_audit_preserves_png_options(self):
        path = str(self.root / "audit.png")
        with patch.dict(os.environ, {"UI_EVIDENCE_MODE": "audit"}):
            evidence.capture(self.page, path=path, full_page=True)
        self.page.screenshot.assert_called_once_with(path=path, full_page=True)

    def test_standalone_defaults_to_audit(self):
        with patch.dict(os.environ, {}, clear=True):
            evidence.capture(self.page, path=str(self.root / "local.png"))
        self.page.screenshot.assert_called_once_with(path=str(self.root / "local.png"))

    def test_failure_captured_even_in_diagnostic_mode(self):
        with patch.dict(os.environ, {"UI_EVIDENCE_MODE": "diagnostic"}):
            evidence.failure_capture(self.page, "failure", full_page=True)
        self.page.screenshot.assert_called_once_with(
            path=str(self.root / "failures" / "failure.png"), full_page=True, timeout=5000
        )

    def test_failure_evidence_preserves_original_exception(self):
        browser = Mock()
        browser.contexts = [Mock(pages=[self.page])]
        original = AssertionError("synthetic test failure")
        self.page.screenshot.side_effect = RuntimeError("browser unavailable")
        with self.assertRaises(AssertionError) as caught:
            with evidence.failure_evidence(browser, "synthetic"):
                raise original
        self.assertIs(caught.exception, original)
        self.page.screenshot.assert_called_once()

    def test_closed_page_and_success_do_not_capture(self):
        browser = Mock()
        self.page.is_closed.return_value = True
        browser.contexts = [Mock(pages=[self.page])]
        with evidence.failure_evidence(browser, "synthetic"):
            pass
        with self.assertRaises(ValueError):
            with evidence.failure_evidence(browser, "synthetic"):
                raise ValueError("synthetic")
        self.page.screenshot.assert_not_called()

    def test_no_open_context_does_not_hide_failure(self):
        browser = Mock()
        browser.contexts = []
        with self.assertRaisesRegex(AssertionError, "before page"):
            with evidence.failure_evidence(browser, "synthetic"):
                raise AssertionError("before page")


    def test_empty_evidence_inventory(self):
        report = evidence.summarize_evidence(self.root)
        self.assertEqual(report, {
            "png_count": 0, "failure_png_count": 0, "known_local_bytes": 0,
            "dimensions": {}, "exact_duplicate_files": 0,
            "unreadable": 0, "invalid_header": 0,
        })

    def test_evidence_inventory_counts_dimensions_and_exact_duplicates(self):
        prefix = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        first = prefix + struct.pack(">II", 320, 240) + b"fixture-one"
        second = prefix + struct.pack(">II", 1440, 4000) + b"fixture-two"
        (self.root / "failures").mkdir()
        (self.root / "a.png").write_bytes(first)
        (self.root / "failures" / "b.png").write_bytes(first)
        (self.root / "c.png").write_bytes(second)
        report = evidence.summarize_evidence(self.root)
        self.assertEqual(report["png_count"], 3)
        self.assertEqual(report["failure_png_count"], 1)
        self.assertEqual(report["dimensions"], {"320x240": 2, "1440x4000": 1})
        self.assertEqual(report["exact_duplicate_files"], 1)
        self.assertEqual(report["known_local_bytes"], 2 * len(first) + len(second))
        self.assertEqual(report["invalid_header"], 0)
        self.assertEqual(len(list(self.root.rglob("*.png"))), 3)

    def test_invalid_png_headers_are_reported_without_deleting_files(self):
        prefix = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        fixtures = [b"not a png", prefix + struct.pack(">II", 0, 240),
                    prefix + struct.pack(">II", 2**31, 240)]
        for index, raw in enumerate(fixtures):
            (self.root / f"invalid-{index}.png").write_bytes(raw)
        report = evidence.summarize_evidence(self.root)
        self.assertEqual(report["invalid_header"], 3)
        self.assertEqual(report["known_local_bytes"], sum(map(len, fixtures)))
        self.assertEqual(report["dimensions"], {})
        self.assertEqual(len(list(self.root.glob("*.png"))), 3)


if __name__ == "__main__":
    unittest.main()
