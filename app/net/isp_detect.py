"""Deteksi ISP otomatis: SSID Wi‑Fi + public IP per-interface + lookup ASN/ISP."""

from __future__ import annotations

import json
import re
import subprocess
import urllib.request
from dataclasses import dataclass
from functools import lru_cache

from app.providers import ProviderInfo, UNKNOWN, detect_provider, provider_by_id


@dataclass(frozen=True)
class IspProbe:
    public_ip: str
    isp_name: str
    org: str
    provider: ProviderInfo
    source: str  # ssid | ip-api | unknown


def current_wifi_ssid() -> str:
    try:
        completed = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
        )
        out = completed.stdout or ""
        for line in out.splitlines():
            if "SSID" in line and "BSSID" not in line:
                parts = line.split(":", 1)
                if len(parts) == 2:
                    return parts[1].strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def public_ip_via_interface(source_ip: str, timeout: float = 4.0) -> str:
    """Ambil public IP keluar lewat adapter tertentu (curl --interface)."""
    if not source_ip:
        return ""
    endpoints = [
        "https://api.ipify.org",
        "https://ifconfig.me/ip",
    ]
    for url in endpoints:
        try:
            completed = subprocess.run(
                ["curl.exe", "-4", "--interface", source_ip, "-sS", "--max-time", str(int(timeout)), url],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout + 2,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            ip = (completed.stdout or "").strip()
            if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", ip):
                return ip
        except (OSError, subprocess.SubprocessError):
            continue
    return ""


@lru_cache(maxsize=64)
def lookup_isp(public_ip: str) -> tuple[str, str]:
    """Return (isp, org) via ip-api.com (gratis, non-commercial)."""
    if not public_ip:
        return "", ""
    url = f"http://ip-api.com/json/{public_ip}?fields=status,isp,org,as,query"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Darkbinary/0.3"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("status") != "success":
            return "", ""
        return str(data.get("isp") or ""), str(data.get("org") or "")
    except Exception:
        return "", ""


def _map_text_to_provider(*parts: str) -> ProviderInfo:
    blob = " ".join(p.lower() for p in parts if p)
    # Urutan spesifik → umum. Hindari "telkom" nyantol di "telekomunikasi selular".
    rules = [
        ("orbit", ("telkomsel", "telekomunikasi selular", "orbit")),
        ("indihome", ("indihome", "indi home", "telkom indonesia", "pt telekomunikasi indonesia")),
        ("myrepublic", ("myrepublic", "my republic")),
        ("biznet", ("biznet",)),
        ("firstmedia", ("first media", "linknet")),
        ("xlhome", ("xl axiata", "xl home", "xl satu", "pt xl")),
        ("iconnet", ("iconnet", "pln icon")),
        ("cbn", ("cbn", "cyber network")),
        ("oxygen", ("oxygen",)),
        ("smartfren", ("smartfren",)),
        ("indosat", ("indosat", "im3", "ioh")),
        ("tri", ("hutchison", "tri indonesia")),
        ("starlink", ("spacex", "starlink")),
        ("wifiid", ("wifi.id",)),
        ("byu", ("by.u", "byu")),
        ("mnc", ("mnc play", "mnc")),
    ]
    for pid, keys in rules:
        if any(k in blob for k in keys):
            return provider_by_id(pid)
    # Fallback ke matcher label/SSID generik (tanpa kunci "telkom" mentah)
    hit = detect_provider(*parts)
    if hit.id == "indihome" and ("selular" in blob or "telkomsel" in blob):
        return provider_by_id("orbit")
    return hit



def probe_adapter_isp(*, ipv4: str, media: str, alias: str = "", description: str = "", label: str = "") -> IspProbe:
    """Deteksi provider untuk LAN maupun Wi‑Fi."""
    ssid = current_wifi_ssid() if media == "wifi" else ""
    # 1) SSID / label / alias dulu (cepat, offline)
    from_local = _map_text_to_provider(ssid, label, alias, description)
    if from_local.id != "unknown":
        return IspProbe(
            public_ip="",
            isp_name=from_local.name,
            org=ssid or from_local.name,
            provider=from_local,
            source="ssid" if ssid else "local",
        )

    public_ip = public_ip_via_interface(ipv4)
    isp, org = lookup_isp(public_ip) if public_ip else ("", "")
    provider = _map_text_to_provider(isp, org, ssid, label, alias, description)
    return IspProbe(
        public_ip=public_ip,
        isp_name=isp or provider.name,
        org=org or ssid,
        provider=provider,
        source="ip-api" if public_ip else "unknown",
    )
