from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def default_settings() -> dict[str, Any]:
    return {
        "labels": {},
        "ping_targets": ["1.1.1.1", "8.8.8.8"],
        "health_interval_sec": 4,
        "potato_mode": False,
        "preferred_hints": {
            "ethernet": "Indihome Optic",
            "wifi": "MyRepublic Air",
        },
    }


class SettingsStore:
    """Persist label & preferensi di %LOCALAPPDATA%\\DualLink\\settings.json."""

    def __init__(self, path: Path | None = None) -> None:
        if path is None:
            base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
            path = base / "DualLink" / "settings.json"
        self.path = path
        self.data = default_settings()
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                merged = default_settings()
                merged.update(raw)
                if "labels" not in merged or not isinstance(merged["labels"], dict):
                    merged["labels"] = {}
                self.data = merged
        except (OSError, json.JSONDecodeError, TypeError):
            self.data = default_settings()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def get_label(self, adapter_key: str, fallback: str = "") -> str:
        labels = self.data.get("labels") or {}
        value = labels.get(adapter_key)
        return value if isinstance(value, str) and value.strip() else fallback

    def set_label(self, adapter_key: str, label: str) -> None:
        if "labels" not in self.data or not isinstance(self.data["labels"], dict):
            self.data["labels"] = {}
        self.data["labels"][adapter_key] = label.strip()
        self.save()

    def health_interval(self) -> float:
        if self.data.get("potato_mode"):
            return 8.0
        try:
            return max(2.0, float(self.data.get("health_interval_sec", 4)))
        except (TypeError, ValueError):
            return 4.0

    def ping_targets(self) -> list[str]:
        targets = self.data.get("ping_targets") or ["1.1.1.1", "8.8.8.8"]
        return [str(t) for t in targets if t]
