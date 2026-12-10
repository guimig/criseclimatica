"""Unit coverage for evidence modes, failure handling and no-file cases."""
import os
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


if __name__ == "__main__":
    unittest.main()
