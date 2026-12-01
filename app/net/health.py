from __future__ import annotations

import re
import statistics
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class HealthResult:
    latency_ms: float | None
    jitter_ms: float | None
    loss_pct: float
    status: str  # Baik | Lemah | Mati
    detail: str


_TIME_RE = re.compile(r"(?:time[=<]|waktu[=<])\s*(\d+)\s*ms", re.IGNORECASE)
_LOSS_RE = re.compile(
    r"\((\d+)%\s*(?:loss|hilang)\)|Lost\s*=\s*\d+\s*\((\d+)%\)",
    re.IGNORECASE,
)


def _ping(source_ip: str, target: str, count: int = 4, timeout_ms: int = 1000) -> tuple[list[float], float]:
    cmd = [
        "ping",
        "-n",
        str(count),
        "-w",
        str(timeout_ms),
        "-S",
        source_ip,
        target,
    ]
    completed = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=max(8, count * (timeout_ms / 1000 + 1)),
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
    )
    out = (completed.stdout or "") + "\n" + (completed.stderr or "")
    rtts = [float(m.group(1)) for m in _TIME_RE.finditer(out)]
    loss = 100.0
    m = _LOSS_RE.search(out)
    if m:
        loss = float(m.group(1) or m.group(2) or 100)
    elif rtts:
        loss = max(0.0, 100.0 * (1.0 - len(rtts) / float(count)))
    return rtts, loss


def _classify(latency: float | None, jitter: float | None, loss: float) -> str:
    if latency is None or loss >= 100:
        return "Mati"
    if loss >= 20 or latency >= 120 or (jitter is not None and jitter >= 40):
        return "Lemah"
    if loss >= 5 or latency >= 60 or (jitter is not None and jitter >= 20):
        return "Lemah"
    return "Baik"


def check_adapter_health(source_ip: str, targets: list[str]) -> HealthResult:
    if not source_ip:
        return HealthResult(None, None, 100.0, "Mati", "Tidak ada IPv4")

    best: HealthResult | None = None
    errors: list[str] = []
    for target in targets:
        try:
            rtts, loss = _ping(source_ip, target)
            latency = statistics.mean(rtts) if rtts else None
            jitter = statistics.pstdev(rtts) if len(rtts) >= 2 else (0.0 if rtts else None)
            status = _classify(latency, jitter, loss)
            detail = f"via {target}"
            candidate = HealthResult(latency, jitter, loss, status, detail)
            if best is None:
                best = candidate
            else:
                # Prefer reachable + lower latency
                score = (loss, latency if latency is not None else 9999.0)
                best_score = (best.loss_pct, best.latency_ms if best.latency_ms is not None else 9999.0)
                if score < best_score:
                    best = candidate
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            errors.append(f"{target}: {exc}")

    if best is None:
        return HealthResult(None, None, 100.0, "Mati", "; ".join(errors) or "Ping gagal")
    return best
