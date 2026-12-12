"""Opt-in visual evidence; diagnostic captures must never replace a test failure."""
from collections import Counter
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import struct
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


def summarize_evidence(root):
    """Read-only PNG metadata; IHDR inspection is not full image validation."""
    paths = sorted(root.rglob("*.png"))
    dimensions, digests = Counter(), Counter()
    known_bytes = unreadable = invalid_header = 0
    for path in paths:
        if path.is_symlink() or not path.is_file():
            unreadable += 1
            continue
        try:
            with path.open("rb") as source:
                header = source.read(24)
                source.seek(0)
                digest = hashlib.file_digest(source, "sha256").hexdigest()
                amount = os.fstat(source.fileno()).st_size
        except OSError:
            unreadable += 1
            continue
        known_bytes += amount
        digests[digest] += 1
        if len(header) != 24 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
            invalid_header += 1
            continue
        width, height = struct.unpack(">II", header[16:24])
        if not (0 < width < 2**31 and 0 < height < 2**31):
            invalid_header += 1
            continue
        dimensions[f"{width}x{height}"] += 1
    return {
        "png_count": len(paths),
        "failure_png_count": sum(p.relative_to(root).parts[0] == "failures" for p in paths),
        "known_local_bytes": known_bytes,
        "dimensions": dict(sorted(dimensions.items())),
        "exact_duplicate_files": sum(count - 1 for count in digests.values()),
        "unreadable": unreadable,
        "invalid_header": invalid_header,
    }
