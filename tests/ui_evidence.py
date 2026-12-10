"""Opt-in visual evidence; diagnostic captures must never replace a test failure."""
from contextlib import contextmanager
import os
from pathlib import Path
import sys

OUTPUT = Path(__file__).resolve().parents[1] / "ui-artifacts"


def capture(page, *, path, **kwargs):
    """Keep standalone runs compatible; CI opts out of routine screenshots."""
    if os.environ.get("UI_EVIDENCE_MODE", "audit") != "audit":
        return
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=path, **kwargs)


def failure_capture(page, name, *, full_page=False):
    """Capture the failing state before browser teardown, best effort only."""
    try:
        target = OUTPUT / "failures" / (name + ".png")
        target.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(target), full_page=full_page, timeout=5000)
    except Exception as error:
        print(f"Could not capture {name}: {type(error).__name__}", file=sys.stderr)


@contextmanager
def failure_evidence(browser, suite):
    """Capture still-open pages on unexpected failure, then re-raise unchanged."""
    try:
        yield
    except Exception:
        try:
            for context_index, context in enumerate(browser.contexts):
                for page_index, page in enumerate(context.pages):
                    if not page.is_closed():
                        failure_capture(page, f"{suite}-context-{context_index}-page-{page_index}")
        except Exception as error:
            print(f"Could not inspect {suite}: {type(error).__name__}", file=sys.stderr)
        raise
