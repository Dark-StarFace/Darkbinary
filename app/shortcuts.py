"""Start Menu / Desktop shortcuts for Darkbinary."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from app.net.privilege import app_executable


def _programs_dir() -> Path:
    return (
        Path(os.environ.get("APPDATA", ""))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "Darkbinary"
    )


def start_menu_shortcut_path() -> Path:
    return _programs_dir() / "Darkbinary.lnk"


def start_menu_admin_shortcut_path() -> Path:
    return _programs_dir() / "Darkbinary (Admin).lnk"


def _target_and_workdir() -> tuple[Path, Path, str]:
    """Return (target, workdir, args). Prefer Darkbinary.exe over Python."""
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable).resolve()
        return exe, exe.parent, ""

    built = app_executable()
    if built is not None:
        return built, built.parent, ""

    root = Path(__file__).resolve().parents[1]
    py = Path(sys.executable)
    pythonw = py.with_name("pythonw.exe")
    target = pythonw if pythonw.is_file() else py
    script = root / "darkbinary_app.py"
    return target, root, f'"{script}"'


def _create_lnk(
    link: Path,
    *,
    target: Path,
    workdir: Path,
    args: str,
    description: str,
    run_as_admin: bool = False,
) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    icon = ""
    root = Path(__file__).resolve().parents[1]
    candidates = [
        target if target.suffix.lower() == ".exe" else None,
        workdir / "assets" / "app_icon.ico",
        workdir / "_internal" / "assets" / "app_icon.ico",
        root / "assets" / "app_icon.ico",
    ]
    for c in candidates:
        if c is not None and c.is_file():
            icon = str(c)
            break

    def q(s: str) -> str:
        return s.replace("'", "''")

    ps = f"""
$W = New-Object -ComObject WScript.Shell
$S = $W.CreateShortcut('{q(str(link))}')
$S.TargetPath = '{q(str(target))}'
$S.WorkingDirectory = '{q(str(workdir))}'
$S.Arguments = '{q(args)}'
$S.WindowStyle = 1
$S.Description = '{q(description)}'
"""
    if icon:
        ps += f"$S.IconLocation = '{q(icon)}'\n"
    ps += "$S.Save()\n"
    if run_as_admin:
        # Set SLDF_RUNAS_USER on the .lnk so "Run as administrator" is sticky
        ps += f"""
$p = '{q(str(link))}'
$b = [System.IO.File]::ReadAllBytes($p)
if ($b.Length -gt 0x15) {{
  $b[0x15] = $b[0x15] -bor 0x20
  [System.IO.File]::WriteAllBytes($p, $b)
}}
"""
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True,
        text=True,
        timeout=20,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
    )


def is_start_menu_installed() -> bool:
    return start_menu_shortcut_path().is_file()


def ensure_start_menu_shortcut() -> Path:
    """Create/update Start Menu shortcuts (normal + Admin)."""
    target, workdir, args = _target_and_workdir()
    link = start_menu_shortcut_path()
    _create_lnk(link, target=target, workdir=workdir, args=args, description="Darkbinary")

    admin_link = start_menu_admin_shortcut_path()
    # Admin shortcut hanya berguna kalau target-nya .exe (icon UAC benar)
    if target.suffix.lower() == ".exe":
        _create_lnk(
            admin_link,
            target=target,
            workdir=workdir,
            args=args,
            description="Darkbinary (Administrator)",
            run_as_admin=True,
        )
    return link


def remove_start_menu_shortcut() -> None:
    for link in (start_menu_shortcut_path(), start_menu_admin_shortcut_path()):
        try:
            if link.exists():
                link.unlink()
        except OSError:
            pass
    parent = _programs_dir()
    try:
        if parent.is_dir() and not any(parent.iterdir()):
            parent.rmdir()
    except OSError:
        pass
