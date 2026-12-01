"""Audit koneksi aktif: process → local IP (hint jalur keluar)."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class ConnRow:
    process: str
    pid: int
    local_address: str
    remote_address: str
    state: str


_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
$rows = Get-NetTCPConnection -State Established |
  Select-Object -First 40 LocalAddress, RemoteAddress, State, OwningProcess
$out = @()
foreach ($r in $rows) {
  $p = Get-Process -Id $r.OwningProcess -ErrorAction SilentlyContinue
  $out += [pscustomobject]@{
    process = if ($p) { $p.ProcessName } else { '?' }
    pid = [int]$r.OwningProcess
    local_address = [string]$r.LocalAddress
    remote_address = [string]$r.RemoteAddress
    state = [string]$r.State
  }
}
$out | ConvertTo-Json -Compress
"""


def list_established(limit: int = 40) -> list[ConnRow]:
    completed = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            _PS,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
    )
    raw = (completed.stdout or "").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    rows = [data] if isinstance(data, dict) else data
    out: list[ConnRow] = []
    for row in rows[:limit]:
        try:
            out.append(
                ConnRow(
                    process=str(row.get("process") or "?"),
                    pid=int(row.get("pid") or 0),
                    local_address=str(row.get("local_address") or ""),
                    remote_address=str(row.get("remote_address") or ""),
                    state=str(row.get("state") or ""),
                )
            )
        except (TypeError, ValueError):
            continue
    return out
