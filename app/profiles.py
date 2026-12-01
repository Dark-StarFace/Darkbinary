"""Profil cepat: Game / Download / Kerja."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class QuickProfile:
    id: str
    label_id: str
    label_en: str
    prefer_media: str  # ethernet | wifi | best
    potato: bool
    description_id: str
    description_en: str


PROFILES = [
    QuickProfile(
        id="game",
        label_id="Mode Game",
        label_en="Game Mode",
        prefer_media="ethernet",
        potato=False,
        description_id="Prioritaskan LAN (latency stabil).",
        description_en="Prefer LAN (stable latency).",
    ),
    QuickProfile(
        id="download",
        label_id="Mode Download",
        label_en="Download Mode",
        prefer_media="wifi",
        potato=False,
        description_id="Prioritaskan Wi‑Fi/FWA (bandwidth).",
        description_en="Prefer Wi‑Fi/FWA (bandwidth).",
    ),
    QuickProfile(
        id="work",
        label_id="Mode Kerja",
        label_en="Work Mode",
        prefer_media="best",
        potato=True,
        description_id="Pilih skor terbaik + ping lebih jarang.",
        description_en="Best score + slower pings.",
    ),
]


def profile_by_id(pid: str) -> QuickProfile | None:
    for p in PROFILES:
        if p.id == pid:
            return p
    return None
