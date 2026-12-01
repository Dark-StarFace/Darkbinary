"""Speed check ringan: unduh file kecil lewat interface tertentu."""

from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass


# ~256 KiB dari Cloudflare — cukup untuk estimasi kasar, tidak berat
_DEFAULT_URL = "https://speed.cloudflare.com/__down?bytes=262144"
_BYTES = 262144


@dataclass(frozen=True)
class SpeedResult:
    mbps: float | None
    elapsed_sec: float
    detail: str


def quick_download_mbps(source_ip: str, *, timeout: float = 8.0, url: str = _DEFAULT_URL) -> SpeedResult:
    """ukur throughput download kecil via curl --interface."""
    if not source_ip:
        return SpeedResult(None, 0.0, "Tidak ada IPv4")
    cmd = [
        "curl.exe",
        "-4",
        "--interface",
        source_ip,
        "-sS",
        "-o",
        "NUL",
        "-w",
        "%{speed_download}",
        "--max-time",
        str(int(timeout)),
        url,
    ]
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout + 2,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return SpeedResult(None, time.perf_counter() - started, str(exc))
    elapsed = time.perf_counter() - started
    raw = (completed.stdout or "").strip()
    try:
        # curl -w speed_download = bytes/sec
        bps = float(raw)
    except ValueError:
        return SpeedResult(None, elapsed, f"parse fail: {raw[:40]}")
    if bps <= 0 or completed.returncode not in (0, None):
        err = (completed.stderr or "").strip()[:80]
        return SpeedResult(None, elapsed, err or f"curl exit {completed.returncode}")
    mbps = (bps * 8.0) / 1_000_000.0
    return SpeedResult(round(mbps, 2), elapsed, f"{_BYTES} B via Cloudflare")
