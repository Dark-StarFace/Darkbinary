"""Deteksi penyedia ISP + logo resmi (idn-finlogos / brand assets)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# id, display name, primary, text, initials, match keys
_PROVIDERS: list[tuple[str, str, str, str, str, tuple[str, ...]]] = [
    ("indihome", "IndiHome", "#E31C23", "#FFFFFF", "IH", ("indihome", "indi home", "telkom")),
    ("myrepublic", "MyRepublic", "#6C2BD9", "#FFFFFF", "MR", ("myrepublic", "my republic", "myrep")),
    ("biznet", "Biznet", "#00A3E0", "#FFFFFF", "BZ", ("biznet",)),
    ("firstmedia", "First Media", "#ED1C24", "#FFFFFF", "FM", ("firstmedia", "first media")),
    ("xlhome", "XL Home", "#1D1A8F", "#FFFFFF", "XL", ("xl home", "xlhome", "xl satu", "xl axiata")),
    ("iconnet", "Iconnet", "#F36C21", "#FFFFFF", "IC", ("iconnet", "icon net")),
    ("cbn", "CBN", "#009639", "#FFFFFF", "CB", ("cbn", "cyber network")),
    ("oxygen", "Oxygen.id", "#00B5E2", "#FFFFFF", "OX", ("oxygen", "oxygen.id")),
    ("mnc", "MNC Play", "#FF6600", "#FFFFFF", "MP", ("mnc play", "mncplay", "mnc")),
    ("orbit", "Telkomsel Orbit", "#ED0226", "#FFFFFF", "OR", ("orbit", "telkomsel orbit")),
    ("byu", "by.U", "#6C2BD9", "#FFFFFF", "BY", ("by.u", "byu")),
    ("smartfren", "Smartfren", "#8B1A7B", "#FFFFFF", "SF", ("smartfren",)),
    ("tri", "Tri", "#EF3F23", "#FFFFFF", "3", ("tri ", "three")),
    ("indosat", "IM3 / Indosat", "#FFCC00", "#1A1A1A", "IM", ("indosat", "im3", "ioh")),
    ("wifiid", "wifi.id", "#00A651", "#FFFFFF", "WI", ("wifi.id", "wifiid")),
    ("starlink", "Starlink", "#000000", "#FFFFFF", "SL", ("starlink",)),
]


@dataclass(frozen=True)
class ProviderInfo:
    id: str
    name: str
    color: str
    text_color: str
    initials: str


UNKNOWN = ProviderInfo("unknown", "ISP", "#64748B", "#FFFFFF", "?")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def detect_provider(*parts: str) -> ProviderInfo:
    blob = _norm(" | ".join(p for p in parts if p))
    if not blob:
        return UNKNOWN
    for pid, name, color, text, initials, keys in _PROVIDERS:
        for key in keys:
            if key in blob:
                return ProviderInfo(pid, name, color, text, initials)
    return UNKNOWN


def provider_by_id(provider_id: str) -> ProviderInfo:
    for pid, name, color, text, initials, _keys in _PROVIDERS:
        if pid == provider_id:
            return ProviderInfo(pid, name, color, text, initials)
    return UNKNOWN


def provider_choices(lang: str = "id") -> list[str]:
    other = "Lainnya" if lang == "id" else "Other"
    return [p[1] for p in _PROVIDERS] + [other]


def provider_id_from_choice(choice: str) -> str:
    for pid, name, *_rest in _PROVIDERS:
        if name == choice:
            return pid
    return "unknown"


def _assets_providers_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "assets" / "providers"


def official_logo_path(provider_id: str) -> Path | None:
    path = _assets_providers_dir() / "official" / f"{provider_id}.png"
    return path if path.is_file() else None


def _fallback_badge(provider_id: str, size: int = 64) -> Image.Image:
    info = provider_by_id(provider_id)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=size // 5, fill=info.color)
    try:
        font = ImageFont.truetype("segoeui.ttf", max(12, size // 3))
    except OSError:
        font = ImageFont.load_default()
    text = info.initials
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((size - tw) / 2, (size - th) / 2 - 1), text, fill=info.text_color, font=font)
    return img


@lru_cache(maxsize=64)
def badge_image(provider_id: str, size: int = 48) -> Image.Image:
    """Prefer logo resmi; fallback inisial brand-color."""
    official = official_logo_path(provider_id)
    if official is not None:
        logo = Image.open(official).convert("RGBA")
        # Fit into square canvas with padding (keep aspect)
        canvas = Image.new("RGBA", (size, size), (255, 255, 255, 0))
        logo.thumbnail((size - 4, size - 4), Image.Resampling.LANCZOS)
        x = (size - logo.width) // 2
        y = (size - logo.height) // 2
        canvas.paste(logo, (x, y), logo)
        return canvas
    return _fallback_badge(provider_id, size)


def ensure_provider_badges(out_dir: Path) -> None:
    """Cache square badges for UI (official when available)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for pid, *_rest in _PROVIDERS:
        path = out_dir / f"{pid}.png"
        badge_image(pid, 64).save(path)
    unknown = out_dir / "unknown.png"
    badge_image("unknown", 64).save(unknown)


def assign_router_labels(adapters: list, lang: str = "id") -> dict[str, str]:
    """Router LAN 1/2 + Router Wi-Fi 1/2 (atau EN)."""
    lan_i = wifi_i = other_i = 0
    out: dict[str, str] = {}
    for adapter in adapters:
        media = getattr(adapter, "media", "other")
        key = adapter.key
        if media == "ethernet":
            lan_i += 1
            out[key] = f"Router LAN {lan_i}" if lang == "id" else f"LAN Router {lan_i}"
        elif media == "wifi":
            wifi_i += 1
            out[key] = f"Router Wi-Fi {wifi_i}" if lang == "id" else f"Wi-Fi Router {wifi_i}"
        else:
            other_i += 1
            out[key] = f"Router {other_i}" if lang == "id" else f"Router {other_i}"
    return out
