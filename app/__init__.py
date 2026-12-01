"""Darkbinary — pilih & monitor dual ISP di Windows."""

from pathlib import Path

__version__ = "0.2.1"


def read_version() -> str:
    """Prefer VERSION file next to frozen exe / repo root."""
    candidates = []
    if getattr(__import__("sys"), "frozen", False):
        candidates.append(Path(__import__("sys").executable).resolve().parent / "VERSION")
    here = Path(__file__).resolve().parent
    candidates.append(here.parent / "VERSION")
    for path in candidates:
        try:
            if path.is_file():
                return path.read_text(encoding="utf-8").strip() or __version__
        except OSError:
            continue
    return __version__
