#!/usr/bin/env python3
"""Darkbinary — entry point (dev + PyInstaller)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _set_windows_app_id() -> None:
    """Agar taskbar pakai icon Darkbinary, bukan Python."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "DarkStarFace.Darkbinary"
        )
    except Exception:
        pass


def main() -> None:
    _set_windows_app_id()
    from app.ui.main_window import DarkbinaryApp
    import customtkinter as ctk

    ctk.set_default_color_theme("blue")
    app = DarkbinaryApp()
    app.mainloop()


if __name__ == "__main__":
    main()
