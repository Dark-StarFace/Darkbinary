from __future__ import annotations

from app.net.health import HealthResult


def link_score(result: HealthResult | None, *, mbps: float | None = None) -> float:
    """0–100. Semakin tinggi semakin bagus.

    Ping/jitter/loss tetap utama. Mbps opsional (speed check ringan) menambah
    sedikit bobot tanpa mendominasi — biar ISP latency bagus tetap unggul.
    """
    if result is None or result.status == "Mati" or result.latency_ms is None:
        return 0.0
    latency = max(1.0, float(result.latency_ms))
    jitter = max(0.0, float(result.jitter_ms or 0.0))
    loss = max(0.0, min(100.0, float(result.loss_pct)))
    # Bobot dasar 0–100 dari kesehatan ping
    lat_part = max(0.0, 45.0 * (1.0 - min(latency, 200.0) / 200.0))
    jit_part = max(0.0, 20.0 * (1.0 - min(jitter, 80.0) / 80.0))
    loss_part = max(0.0, 20.0 * (1.0 - loss / 100.0))
    base = lat_part + jit_part + loss_part
    # Throughput: 0–15 poin, saturasi ~40 Mbps pada unduhan kecil
    if mbps is not None and mbps > 0:
        speed_part = max(0.0, min(15.0, 15.0 * (min(mbps, 40.0) / 40.0)))
        base += speed_part
    else:
        # Tanpa speed sample, beri ruang netral agar skala tetap ~100
        base += 7.5
    return round(min(100.0, base), 1)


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
