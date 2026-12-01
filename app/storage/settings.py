from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

from app.themes import DEFAULT_APPEARANCE, DEFAULT_THEME, THEME_IDS
from app.updater import DEFAULT_REPO


def app_dir() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    return base / "Darkbinary"


def default_settings() -> dict[str, Any]:
    return {
        "labels": {},
        "ping_targets": ["1.1.1.1", "8.8.8.8"],
        "health_interval_sec": 5,
        "potato_mode": False,
        # Hint generik — numbering diisi saat discover (Router LAN 1, Wi-Fi 1, …)
        "preferred_hints": {},

        "appearance": DEFAULT_APPEARANCE,
        "theme": DEFAULT_THEME,
        "language": "id",
        "check_updates": True,
        "github_repo": DEFAULT_REPO,
        "window_geometry": "1100x780",
        "auto_mode": False,
        "minimize_to_tray": True,
        "startup": False,
        "custom_logos": {},
        "launch_rules": [],
        "active_profile": "",
    }


_LEGACY_HINTS = {
    "indihome optic": "",
    "myrepublic air": "",
    "tautan lan": "",
    "tautan wi‑fi": "",
    "tautan wi-fi": "",
}


class SettingsStore:
    """Persist preferensi di %LOCALAPPDATA%\\Darkbinary\\settings.json."""

    def __init__(self, path: Path | None = None) -> None:
        if path is None:
            path = app_dir() / "settings.json"
        self.path = path
        self.data = default_settings()
        self._maybe_migrate_from_duallink()
        self.load()
        self._normalize_legacy_hints()

    def _maybe_migrate_from_duallink(self) -> None:
        if self.path.exists():
            return
        old = Path(os.environ.get("LOCALAPPDATA", "")) / "DualLink" / "settings.json"
        if old.is_file():
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(old, self.path)
            except OSError:
                pass

    def _normalize_legacy_hints(self) -> None:
        hints = self.data.get("preferred_hints")
        if not isinstance(hints, dict):
            return
        changed = False
        for key in ("ethernet", "wifi"):
            val = str(hints.get(key) or "").strip().lower()
            if val in _LEGACY_HINTS:
                hints[key] = _LEGACY_HINTS[val]
                changed = True
        if changed:
            self.data["preferred_hints"] = hints
            self.save()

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
                if merged.get("theme") not in THEME_IDS:
                    merged["theme"] = DEFAULT_THEME
                if merged.get("appearance") not in {"light", "dark"}:
                    merged["appearance"] = DEFAULT_APPEARANCE
                if merged.get("language") not in {"id", "en"}:
                    merged["language"] = "id"
                self.data = merged
        except (OSError, json.JSONDecodeError, TypeError):
            self.data = default_settings()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def update(self, **kwargs: Any) -> None:
        self.data.update(kwargs)
        self.save()

    def lang(self) -> str:
        return "en" if self.data.get("language") == "en" else "id"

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
            return 10.0
        try:
            return max(3.0, float(self.data.get("health_interval_sec", 5)))
        except (TypeError, ValueError):
            return 5.0

    def ping_targets(self) -> list[str]:
        targets = self.data.get("ping_targets") or ["1.1.1.1", "8.8.8.8"]
        return [str(t) for t in targets if t]
