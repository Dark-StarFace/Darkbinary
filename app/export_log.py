from __future__ import annotations

from datetime import datetime
from pathlib import Path


def export_action_log(lines: list[str], dest_dir: Path | None = None) -> Path:
    dest_dir = dest_dir or Path.home() / "Documents" / "Darkbinary"
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = dest_dir / f"darkbinary_log_{stamp}.txt"
    header = f"Darkbinary log export — {datetime.now().isoformat(timespec='seconds')}\n"
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    return path


def export_health_report(
    rows: list[dict],
    dest_dir: Path | None = None,
) -> Path:
    dest_dir = dest_dir or Path.home() / "Documents" / "Darkbinary"
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = dest_dir / f"darkbinary_health_{stamp}.csv"
    lines = ["label,media,ipv4,public_ip,provider,latency_ms,jitter_ms,loss_pct,score"]
    for r in rows:
        lines.append(
            ",".join(
                str(r.get(k, "")).replace(",", ";")
                for k in (
                    "label",
                    "media",
                    "ipv4",
                    "public_ip",
                    "provider",
                    "latency_ms",
                    "jitter_ms",
                    "loss_pct",
                    "score",
                )
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
