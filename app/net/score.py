from __future__ import annotations

from app.net.health import HealthResult


def link_score(result: HealthResult | None) -> float:
    """0–100. Semakin tinggi semakin bagus."""
    if result is None or result.status == "Mati" or result.latency_ms is None:
        return 0.0
    latency = max(1.0, float(result.latency_ms))
    jitter = max(0.0, float(result.jitter_ms or 0.0))
    loss = max(0.0, min(100.0, float(result.loss_pct)))
    # Bobot mirip network scoring sederhana
    lat_part = max(0.0, 50.0 * (1.0 - min(latency, 200.0) / 200.0))
    jit_part = max(0.0, 25.0 * (1.0 - min(jitter, 80.0) / 80.0))
    loss_part = max(0.0, 25.0 * (1.0 - loss / 100.0))
    return round(lat_part + jit_part + loss_part, 1)


def score_label(score: float, lang: str = "id") -> str:
    if score >= 80:
        return "Excellent" if lang == "en" else "Unggul"
    if score >= 60:
        return "Good" if lang == "en" else "Baik"
    if score >= 35:
        return "Fair" if lang == "en" else "Cukup"
    if score > 0:
        return "Poor" if lang == "en" else "Lemah"
    return "Down" if lang == "en" else "Mati"
