"""Tema Darkbinary — pola Darklyra (appearance + accent)."""

from __future__ import annotations

from typing import TypedDict


class ThemeColors(TypedDict):
    bg: str
    panel: str
    panel2: str
    border: str
    teal: str
    teal_hover: str
    teal_soft: str
    teal_deep: str
    text: str
    muted: str
    accent: str
    star: str
    card_idle: str
    card_selected: str
    ok: str
    warn: str
    bad: str


_ACCENTS: dict[str, dict[str, str]] = {
    "teal": {
        "label": "Teal",
        "teal": "#0D9488",
        "teal_hover": "#14B8A6",
        "teal_soft_light": "#CCFBF1",
        "teal_soft_dark": "#134E4A",
        "teal_deep": "#0F766E",
        "accent": "#FB7185",
    },
    "ocean": {
        "label": "Laut / Nebula",
        "teal": "#0284C7",
        "teal_hover": "#0EA5E9",
        "teal_soft_light": "#E0F2FE",
        "teal_soft_dark": "#0C4A6E",
        "teal_deep": "#0369A1",
        "accent": "#38BDF8",
    },
    "forest": {
        "label": "Hutan",
        "teal": "#16A34A",
        "teal_hover": "#22C55E",
        "teal_soft_light": "#DCFCE7",
        "teal_soft_dark": "#14532D",
        "teal_deep": "#15803D",
        "accent": "#84CC16",
    },
    "sunset": {
        "label": "Senja",
        "teal": "#EA580C",
        "teal_hover": "#F97316",
        "teal_soft_light": "#FFEDD5",
        "teal_soft_dark": "#7C2D12",
        "teal_deep": "#C2410C",
        "accent": "#F43F5E",
    },
    "violet": {
        "label": "Ungu Galaksi",
        "teal": "#7C3AED",
        "teal_hover": "#8B5CF6",
        "teal_soft_light": "#EDE9FE",
        "teal_soft_dark": "#4C1D95",
        "teal_deep": "#6D28D9",
        "accent": "#EC4899",
    },
}

THEME_IDS = tuple(_ACCENTS.keys())
THEME_LABELS = {k: v["label"] for k, v in _ACCENTS.items()}
DEFAULT_THEME = "ocean"
DEFAULT_APPEARANCE = "dark"


def resolve_theme(appearance: str, accent: str) -> ThemeColors:
    appearance = appearance if appearance in {"light", "dark"} else DEFAULT_APPEARANCE
    pack = _ACCENTS.get(accent) or _ACCENTS[DEFAULT_THEME]
    dark = appearance == "dark"
    if dark:
        return ThemeColors(
            bg="#0B1220",
            panel="#111827",
            panel2="#1E293B",
            border="#334155",
            teal=pack["teal"],
            teal_hover=pack["teal_hover"],
            teal_soft=pack["teal_soft_dark"],
            teal_deep=pack["teal_deep"],
            text="#E2E8F0",
            muted="#94A3B8",
            accent=pack["accent"],
            star="#FFFFFF",
            card_idle="#334155",
            card_selected=pack["teal"],
            ok="#34D399",
            warn="#FBBF24",
            bad="#F87171",
        )
    return ThemeColors(
        bg="#F5F7FB",
        panel="#FFFFFF",
        panel2="#F0F4FA",
        border="#D8E0EC",
        teal=pack["teal"],
        teal_hover=pack["teal_hover"],
        teal_soft=pack["teal_soft_light"],
        teal_deep=pack["teal_deep"],
        text="#1E293B",
        muted="#64748B",
        accent=pack["accent"],
        star="#FFFFFF",
        card_idle="#E2E8F0",
        card_selected=pack["teal"],
        ok="#059669",
        warn="#D97706",
        bad="#DC2626",
    )
