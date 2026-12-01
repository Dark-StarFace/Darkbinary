"""Deteksi penyedia ISP + badge warna (mark generik, bukan logo resmi)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# id, display name, primary, secondary, initials
_PROVIDERS: list[tuple[str, str, str, str, str, tuple[str, ...]]] = [
    ("indihome", "IndiHome", "#E31C23", "#FFFFFF", "IH", ("indihome", "indi home", "telkom")),
    ("myrepublic", "MyRepublic", "#6C2BD9", "#FFFFFF", "MR", ("myrepublic", "my republic", "myrep")),
    ("biznet", "Biznet", "#00A3E0", "#FFFFFF", "BZ", ("biznet",)),
    ("firstmedia", "First Media", "#ED1C24", "#FFFFFF", "FM", ("firstmedia", "first media", "fm ")),
    ("xlhome", "XL Home", "#1D1A8F", "#FFFFFF", "XL", ("xl home", "xlhome", "xl axiata", "xlhome")),
    ("iconnet", "Iconnet", "#F36C21", "#FFFFFF", "IC", ("iconnet", "icon net")),
    ("cbn", "CBN", "#009639", "#FFFFFF", "CB", ("cbn", "cyber network")),
    ("oxygen", "Oxygen.id", "#00B5E2", "#FFFFFF", "OX", ("oxygen", "oxygen.id")),
    ("mnc", "MNC Play", "#FF6600", "#FFFFFF", "MP", ("mnc play", "mncplay", "mnc")),
    ("orbit", "Telkomsel Orbit", "#ED0226", "#FFFFFF", "OR", ("orbit", "telkomsel orbit")),
    ("byu", "by.U", "#6C2BD9", "#FFFFFF", "BY", ("by.u", "byu")),
    ("smartfren", "Smartfren", "#8B1A7B", "#FFFFFF", "SF", ("smartfren",)),
    ("tri", "Tri", "#EF3F23", "#FFFFFF", "3", ("tri ", " 3 ", "three")),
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


def provider_choices() -> list[str]:
    return [p[1] for p in _PROVIDERS] + ["Lainnya"]


@lru_cache(maxsize=64)
def badge_image(provider_id: str, size: int = 36) -> Image.Image:
    info = next((ProviderInfo(p[0], p[1], p[2], p[3], p[4]) for p in _PROVIDERS if p[0] == provider_id), UNKNOWN)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=size // 4, fill=info.color)
    # stylized mark: two small nodes + arc (dual-link hint) behind initials
    try:
        font = ImageFont.truetype("segoeui.ttf", max(10, size // 3))
    except OSError:
        font = ImageFont.load_default()
    text = info.initials
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((size - tw) / 2, (size - th) / 2 - 1), text, fill=info.text_color, font=font)
    return img


def ensure_provider_badges(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for pid, *_rest in _PROVIDERS:
        path = out_dir / f"{pid}.png"
        if not path.exists():
            badge_image(pid, 64).save(path)
    unknown = out_dir / "unknown.png"
    if not unknown.exists():
        badge_image("unknown", 64).save(unknown)
