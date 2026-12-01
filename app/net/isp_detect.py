"""Deteksi ISP bawaan dari jaringan (public IP + ASN).

Prinsip:
- Logo/provider = hasil lookup ASN/ISP publik per-adapter
- BUKAN dari label user, BUKAN dari preferensi pembuat app
- Katalog ASN = daftar ISP Indonesia umum (siapa pun yang pakai app)
"""

from __future__ import annotations

import json
import re
import subprocess
import urllib.request
from dataclasses import dataclass
from functools import lru_cache

from app.providers import ProviderInfo, UNKNOWN, provider_by_id


@dataclass(frozen=True)
class IspProbe:
    public_ip: str
    isp_name: str
    org: str
    as_text: str
    provider: ProviderInfo
    source: str  # ip-api | ssid-hint | unknown
    raw_isp: str = ""


# Katalog ASN/ISP publik Indonesia (bukan setup satu user).
# Urutan: spesifik → umum. Cocokkan ke asname / as / isp / org.
_ASN_CATALOG: list[tuple[str, tuple[str, ...]]] = [
    ("myrepublic", ("myrepublic-as", "myrepublic", "eka mas republik", "as63859")),
    ("orbit", ("telkomsel-asn", "telkomsel", "telekomunikasi selular", "as23693")),
    ("indihome", ("telkom-as-id", "indihome", "as7713", "telkom indonesia")),
    ("biznet", ("biznet", "as17451")),
    ("firstmedia", ("first media", "firstmedia", "linknet", "as23700")),
    ("xlhome", ("xl axiata", "xl-as", "xl home", "xl satu", "as24203")),
    ("iconnet", ("iconnet", "pln icon")),
    ("cbn", ("cbn-", "cyber network", "as135478")),
    ("oxygen", ("oxygen")),
    ("smartfren", ("smartfren", "as18004")),
    ("indosat", ("indosat", "im3", "ioh", "as4761")),
    ("tri", ("hutchison", "three-as", "tri indonesia", "as45727")),
    ("starlink", ("spacex", "starlink")),
    ("wifiid", ("wifi.id",)),
    ("byu", ("by.u",)),
    ("mnc", ("mnc play", "mnc-")),
]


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
    if not source_ip:
        return ""
    for url in ("https://api.ipify.org", "https://ifconfig.me/ip"):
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


@lru_cache(maxsize=128)
def lookup_isp(public_ip: str) -> tuple[str, str, str, str]:
    """Return (isp, org, as_field, asname) via ip-api."""
    if not public_ip:
        return "", "", "", ""
    url = f"http://ip-api.com/json/{public_ip}?fields=status,isp,org,as,asname,query"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Darkbinary/0.3"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("status") != "success":
            return "", "", "", ""
        return (
            str(data.get("isp") or ""),
            str(data.get("org") or ""),
            str(data.get("as") or ""),
            str(data.get("asname") or ""),
        )
    except Exception:
        return "", "", "", ""


def clear_isp_cache() -> None:
    lookup_isp.cache_clear()


def map_network_to_provider(*parts: str) -> ProviderInfo:
    blob = " ".join(p.lower() for p in parts if p)
    if not blob:
        return UNKNOWN
    # Jangan biarkan "telekomunikasi indonesia" menelan Telkomsel:
    # Telkomsel dicek lebih dulu di katalog.
    for pid, keys in _ASN_CATALOG:
        if any(k in blob for k in keys):
            return provider_by_id(pid)
    return UNKNOWN


def _ssid_looks_like_provider(ssid: str) -> bool:
    """SSID rumah generik ('DarkStar…') diabaikan; hanya jika memuat nama ISP."""
    if not ssid or len(ssid) < 3:
        return False
    return map_network_to_provider(ssid).id != "unknown"


def probe_adapter_isp(
    *,
    ipv4: str,
    media: str,
    alias: str = "",
    description: str = "",
    label: str = "",
) -> IspProbe:
    """Deteksi provider bawaan dari IP publik adapter.

    ``label`` / alias / description diabaikan agar setup pembuat app
    tidak ikut menular ke user lain.
    """
    _ = (alias, description, label)

    ssid = current_wifi_ssid() if media == "wifi" else ""
    public_ip = public_ip_via_interface(ipv4)

    if public_ip:
        isp, org, as_field, asname = lookup_isp(public_ip)
        # SSID hanya sebagai tie-break lemah jika ASN kosong — tidak override ASN kuat
        provider = map_network_to_provider(asname, as_field, isp, org)
        if provider.id == "unknown" and _ssid_looks_like_provider(ssid):
            provider = map_network_to_provider(ssid)
        # Nama pendek di kartu; ASN / PT di kolom terpisah (netral ke jaringan user)
        if provider.id != "unknown":
            display = provider.name
        else:
            # Jangan taruh nama PT panjang di baris Provider
            display = "Penyedia lain"
        asn_num = ""
        m = re.search(r"AS\d+", as_field.upper()) if as_field else None
        if m:
            asn_num = m.group(0)
        elif as_field:
            asn_num = as_field.strip()
        as_bits = [b for b in (asn_num, asname) if b]
        as_text = " · ".join(as_bits) if as_bits else ""
        return IspProbe(
            public_ip=public_ip,
            isp_name=display,
            org=(org or isp or "").strip(),
            as_text=as_text,
            provider=provider if provider.id != "unknown" else ProviderInfo(
                "unknown", display, "#64748B", "#FFFFFF", "?"
            ),
            source="ip-api",
            raw_isp=isp,
        )

    if _ssid_looks_like_provider(ssid):
        provider = map_network_to_provider(ssid)
        return IspProbe("", provider.name, ssid, "", provider, "ssid-hint", ssid)

    return IspProbe("", "Belum terdeteksi", "", "", UNKNOWN, "unknown", "")
