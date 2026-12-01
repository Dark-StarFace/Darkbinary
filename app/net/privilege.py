"""Deteksi Admin + relaunch elevated (UAC)."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def project_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def app_executable() -> Path | None:
    """Binary yang aman di-elevate supaya UAC tampil icon Darkbinary, bukan Python."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve()
    root = project_root()
    candidates = [
        root / "dist" / "Darkbinary" / "Darkbinary.exe",
        root / "dist_build" / "Darkbinary" / "Darkbinary.exe",
        root / "Darkbinary.exe",
        root / "release" / "Darkbinary.exe",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def admin_bat() -> Path | None:
    root = project_root()
    for path in (
        root / "Buka Darkbinary (Admin).bat",
        root / "scripts" / "Buka Darkbinary (Admin).bat",
    ):
        if path.is_file():
            return path
    return None


def relaunch_as_admin() -> tuple[bool, str]:
    """Minta UAC lalu buka ulang sebagai Admin.

    Prefer ``Darkbinary.exe`` agar icon UAC = Darkbinary.
    Return (ok, message).
    """
    if is_admin():
        return True, "Sudah mode administrator"

    def _interpret(rc: int, label: str) -> tuple[bool, str]:
        # ShellExecuteW: >32 sukses; 1223 = user cancel UAC
        if rc > 32:
            return True, label
        if rc == 1223:
            return False, "UAC dibatalkan — Darkbinary tetap berjalan (mode biasa)."
        return False, f"Gagal elevate (kode {rc}). Coba Start Menu “Darkbinary (Admin)”."

    exe = app_executable()
    if exe is not None:
        # runas → UAC pakai icon Darkbinary.exe
        rc = int(
            ctypes.windll.shell32.ShellExecuteW(
                None,
                "runas",
                str(exe),
                None,
                str(exe.parent),
                1,
            )
        )
        return _interpret(rc, f"Elevating {exe.name}")

    bat = admin_bat()
    if bat is not None:
        # Fallback: elevate bat (icon bisa cmd), lalu bat menjalankan python/exe
        rc = int(
            ctypes.windll.shell32.ShellExecuteW(
                None,
                "runas",
                str(bat),
                None,
                str(bat.parent),
                1,
            )
        )
        return _interpret(
            rc,
            "Elevating via Admin.bat (bangun Darkbinary.exe biar icon UAC benar)",
        )

    return False, "Darkbinary.exe belum ada — build dulu (scripts/build_release.ps1) lalu coba lagi"
