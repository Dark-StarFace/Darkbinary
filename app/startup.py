"""Opsional: jalankan Darkbinary saat Windows start (shortcut Startup folder)."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def startup_shortcut_path() -> Path:
    start = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
    return start / "Darkbinary.lnk"


def is_startup_enabled() -> bool:
    return startup_shortcut_path().is_file()


def _target_exe() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable)
    # Dev: bat admin optional — use pythonw + darkbinary_app
    root = Path(__file__).resolve().parents[1]
    return root / "darkbinary_app.py"


def set_startup(enabled: bool) -> None:
    link = startup_shortcut_path()
    if not enabled:
        if link.exists():
            link.unlink()
        return
    target = _target_exe()
    workdir = str(target.parent)
    # Create .lnk via PowerShell
    ps = f"""
$W = New-Object -ComObject WScript.Shell
$S = $W.CreateShortcut('{link}')
$S.TargetPath = '{target}'
$S.WorkingDirectory = '{workdir}'
$S.WindowStyle = 1
$S.Description = 'Darkbinary'
$S.Save()
"""
    import subprocess

    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True,
        text=True,
        timeout=15,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
    )
