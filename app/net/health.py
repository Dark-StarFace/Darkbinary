from __future__ import annotations

import re
import statistics
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass


@dataclass(frozen=True)
class HealthResult:
    latency_ms: float | None
    jitter_ms: float | None
    loss_pct: float
    status: str  # Baik | Lemah | Mati  (status key; UI maps via i18n if needed)
    detail: str


_TIME_RE = re.compile(r"(?:time[=<]|waktu[=<])\s*(\d+)\s*ms", re.IGNORECASE)
_LOSS_RE = re.compile(
    r"\((\d+)%\s*(?:loss|hilang)\)|Lost\s*=\s*\d+\s*\((\d+)%\)",
    re.IGNORECASE,
)


def _ping(source_ip: str, target: str, count: int = 2, timeout_ms: int = 700) -> tuple[list[float], float]:
    """Fast ping: few echoes, short timeout, no window flash."""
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
        timeout=max(3.5, count * (timeout_ms / 1000 + 0.4)),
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
    """Ping first reachable target only (fast path). Fallback ke target berikutnya jika gagal."""
    if not source_ip:
        return HealthResult(None, None, 100.0, "Mati", "Tidak ada IPv4")

    errors: list[str] = []
    use_targets = targets or ["1.1.1.1"]
    for target in use_targets:
        try:
            rtts, loss = _ping(source_ip, target)
            latency = statistics.mean(rtts) if rtts else None
            jitter = statistics.pstdev(rtts) if len(rtts) >= 2 else (0.0 if rtts else None)
            status = _classify(latency, jitter, loss)
            result = HealthResult(latency, jitter, loss, status, f"via {target}")
            # Stop early if reachable — jangan nunggu target kedua
            if latency is not None and loss < 100:
                return result
            if status != "Mati":
                return result
            errors.append(f"{target}: loss {loss:.0f}%")
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            errors.append(f"{target}: {exc}")

    return HealthResult(None, None, 100.0, "Mati", "; ".join(errors) or "Ping gagal")


def check_many(adapters: list[tuple[int, str]], targets: list[str]) -> dict[int, HealthResult]:
    """Health check paralel per adapter."""
    results: dict[int, HealthResult] = {}
    if not adapters:
        return results

    def _one(item: tuple[int, str]) -> tuple[int, HealthResult]:
        idx, ip = item
        return idx, check_adapter_health(ip, targets)

    workers = min(4, len(adapters))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_one, item) for item in adapters]
        for fut in as_completed(futures):
            try:
                idx, result = fut.result()
                results[idx] = result
            except Exception as exc:  # noqa: BLE001
                # Should be rare; caller maps missing indexes
                _ = exc
    return results
