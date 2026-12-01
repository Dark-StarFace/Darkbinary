"""Riwayat health per tautan (JSONL, retensi 24 jam)."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.storage.settings import app_dir

RETENTION_SEC = 24 * 3600


@dataclass(frozen=True)
class HistorySample:
    ts: float
    key: str
    label: str
    latency_ms: float | None
    jitter_ms: float | None
    loss_pct: float
    score: float
    mbps: float | None = None


def history_path() -> Path:
    return app_dir() / "health_history.jsonl"


def append_sample(sample: HistorySample) -> None:
    path = history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "ts": sample.ts,
        "key": sample.key,
        "label": sample.label,
        "latency_ms": sample.latency_ms,
        "jitter_ms": sample.jitter_ms,
        "loss_pct": sample.loss_pct,
        "score": sample.score,
        "mbps": sample.mbps,
    }
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _parse_line(line: str) -> dict[str, Any] | None:
    line = line.strip()
    if not line:
        return None
    try:
        raw = json.loads(line)
    except json.JSONDecodeError:
        return None
    return raw if isinstance(raw, dict) else None


def load_samples(*, hours: float = 24.0, key: str | None = None) -> list[HistorySample]:
    path = history_path()
    if not path.is_file():
        return []
    cutoff = time.time() - max(0.25, hours) * 3600
    out: list[HistorySample] = []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    for line in lines:
        raw = _parse_line(line)
        if not raw:
            continue
        try:
            ts = float(raw.get("ts") or 0)
        except (TypeError, ValueError):
            continue
        if ts < cutoff:
            continue
        k = str(raw.get("key") or "")
        if key and k != key:
            continue
        out.append(
            HistorySample(
                ts=ts,
                key=k,
                label=str(raw.get("label") or k),
                latency_ms=_opt_float(raw.get("latency_ms")),
                jitter_ms=_opt_float(raw.get("jitter_ms")),
                loss_pct=float(raw.get("loss_pct") or 0),
                score=float(raw.get("score") or 0),
                mbps=_opt_float(raw.get("mbps")),
            )
        )
    return out


def prune_old(*, retention_sec: float = RETENTION_SEC) -> None:
    path = history_path()
    if not path.is_file():
        return
    cutoff = time.time() - retention_sec
    keep: list[str] = []
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            raw = _parse_line(line)
            if not raw:
                continue
            try:
                if float(raw.get("ts") or 0) >= cutoff:
                    keep.append(json.dumps(raw, ensure_ascii=False))
            except (TypeError, ValueError):
                continue
        path.write_text("\n".join(keep) + ("\n" if keep else ""), encoding="utf-8")
    except OSError:
        pass


def summarize(samples: list[HistorySample]) -> dict[str, Any]:
    if not samples:
        return {"count": 0}
    lats = [s.latency_ms for s in samples if s.latency_ms is not None]
    scores = [s.score for s in samples]
    losses = [s.loss_pct for s in samples]
    mbps = [s.mbps for s in samples if s.mbps is not None]
    return {
        "count": len(samples),
        "avg_latency": round(sum(lats) / len(lats), 1) if lats else None,
        "max_latency": round(max(lats), 1) if lats else None,
        "avg_score": round(sum(scores) / len(scores), 1) if scores else None,
        "min_score": round(min(scores), 1) if scores else None,
        "avg_loss": round(sum(losses) / len(losses), 1) if losses else None,
        "avg_mbps": round(sum(mbps) / len(mbps), 2) if mbps else None,
        "down_pct": round(100.0 * sum(1 for s in samples if s.score <= 0) / len(samples), 1),
    }


def _opt_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
