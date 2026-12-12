"""Chromium proof of evidence modes using a local page and disposable PNGs."""
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from ui_evidence import capture, failure_evidence
import ui_evidence


def main():
    from playwright.sync_api import sync_playwright

    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        root = Path(folder)
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 320, "height": 240})
        page.set_content("<h1>Local synthetic evidence</h1><p>42 mm</p>")
        try:
            with patch.object(ui_evidence, "OUTPUT", root):
                with patch.dict(os.environ, {"UI_EVIDENCE_MODE": "diagnostic"}):
                    capture(page, path=str(root / "routine.png"))
                    assert not list(root.rglob("*.png")), "diagnostic success generated PNG"
                    original = AssertionError("controlled synthetic failure")
                    try:
                        with failure_evidence(browser, "synthetic"):
                            raise original
                    except AssertionError as error:
                        assert error is original
                    else:
                        raise AssertionError("failure was suppressed")
                    failed = list((root / "failures").glob("*.png"))
                    assert len(failed) == 1
                    assert failed[0].read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
                with patch.dict(os.environ, {"UI_EVIDENCE_MODE": "audit"}):
                    capture(page, path=str(root / "audit.png"), full_page=True)
                    assert (root / "audit.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        finally:
            browser.close()
    print("Synthetic Chromium evidence: diagnostic success=0 PNG, controlled failure=1 PNG, audit=1 PNG; no files retained.")


if __name__ == "__main__":
    main()
