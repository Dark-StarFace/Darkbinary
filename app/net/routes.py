from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class MetricSnapshot:
    captured_at: str
    metrics: dict[int, int]  # interface_index -> InterfaceMetric


def _ps(script: str) -> str:
    completed = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            script,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=45,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
    )
    if completed.returncode != 0:
        err = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(err or f"PowerShell gagal (kode {completed.returncode})")
    return (completed.stdout or "").strip()


def capture_metrics(interface_indexes: list[int] | None = None) -> MetricSnapshot:
    if interface_indexes:
        idxs = ",".join(str(i) for i in interface_indexes)
        filter_clause = f"Where-Object {{ @({idxs}) -contains $_.InterfaceIndex }}"
    else:
        filter_clause = "Where-Object { $_.ConnectionState -eq 'Connected' -or $_.Dhcp -ne $null }"

    script = f"""
$ErrorActionPreference = 'Stop'
$rows = Get-NetIPInterface -AddressFamily IPv4 |
  {filter_clause} |
  Select-Object InterfaceIndex, InterfaceMetric
$rows | ConvertTo-Json -Compress
"""
    raw = _ps(script)
    metrics: dict[int, int] = {}
    if raw:
        data = json.loads(raw)
        rows = [data] if isinstance(data, dict) else data
        for row in rows:
            try:
                metrics[int(row["InterfaceIndex"])] = int(row["InterfaceMetric"])
            except (KeyError, TypeError, ValueError):
                continue
    return MetricSnapshot(
        captured_at=datetime.now().isoformat(timespec="seconds"),
        metrics=metrics,
    )


def apply_primary(primary_index: int, other_indexes: list[int], primary_metric: int = 10, other_metric: int = 50) -> list[str]:
    """Set interface metric so primary wins. Returns log lines of commands."""
    logs: list[str] = []
    commands = [
        (
            primary_index,
            primary_metric,
            f"Set-NetIPInterface -InterfaceIndex {primary_index} -AddressFamily IPv4 -InterfaceMetric {primary_metric}",
        )
    ]
    for idx in other_indexes:
        if idx == primary_index:
            continue
        commands.append(
            (
                idx,
                other_metric,
                f"Set-NetIPInterface -InterfaceIndex {idx} -AddressFamily IPv4 -InterfaceMetric {other_metric}",
            )
        )

    for idx, metric, cmd in commands:
        _ps(cmd)
        logs.append(f"{datetime.now().isoformat(timespec='seconds')} | OK | idx={idx} metric={metric} | {cmd}")
    return logs


def restore_metrics(snapshot: MetricSnapshot) -> list[str]:
    logs: list[str] = []
    if not snapshot.metrics:
        raise RuntimeError("Snapshot metric kosong — tidak ada yang bisa dipulihkan.")
    for idx, metric in snapshot.metrics.items():
        cmd = (
            f"Set-NetIPInterface -InterfaceIndex {idx} -AddressFamily IPv4 -InterfaceMetric {metric}"
        )
        _ps(cmd)
        logs.append(
            f"{datetime.now().isoformat(timespec='seconds')} | REVERT | idx={idx} metric={metric} | {cmd}"
        )
    return logs
