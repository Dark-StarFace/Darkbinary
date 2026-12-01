from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class AdapterInfo:
    interface_index: int
    alias: str
    description: str
    ipv4: str
    gateway: str
    mac: str
    metric: int | None
    media: str  # ethernet | wifi | other
    status: str

    @property
    def key(self) -> str:
        """Stable-ish key for label storage."""
        mac = (self.mac or "").replace(":", "").lower()
        if mac and mac != "000000000000":
            return f"mac:{mac}"
        return f"idx:{self.interface_index}:{self.alias}"

    def suggested_label(self, hints: dict[str, str] | None = None, *, lang: str = "id", index: int = 1) -> str:
        """Label generik Router LAN/Wi-Fi bernomor — bukan ISP milik satu user."""
        hints = hints or {}
        if self.media == "ethernet":
            return hints.get("ethernet") or (f"Router LAN {index}" if lang == "id" else f"LAN Router {index}")
        if self.media == "wifi":
            return hints.get("wifi") or (f"Router Wi-Fi {index}" if lang == "id" else f"Wi-Fi Router {index}")
        return self.alias or self.description or (f"Router {index}" if lang == "id" else f"Router {index}")




_PS_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$cfgs = Get-NetIPConfiguration -Detailed | Where-Object {
  $_.NetAdapter.Status -eq 'Up' -and
  $_.IPv4Address -ne $null -and
  $_.IPv4DefaultGateway -ne $null
}
$result = @()
foreach ($c in $cfgs) {
  $adapter = $c.NetAdapter
  $ip = ($c.IPv4Address | Select-Object -First 1).IPAddress
  $gw = ($c.IPv4DefaultGateway | Select-Object -First 1).NextHop
  $mac = $adapter.MacAddress
  $ifIndex = $adapter.ifIndex
  $metric = $null
  try {
    $iface = Get-NetIPInterface -InterfaceIndex $ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue
    if ($iface) { $metric = [int]$iface.InterfaceMetric }
  } catch {}
  $media = 'other'
  $type = ($adapter.MediaType + ' ' + $adapter.InterfaceDescription + ' ' + $adapter.Name).ToLower()
  if ($type -match '802\.11|wi-?fi|wireless|wlan') { $media = 'wifi' }
  elseif ($type -match '802\.3|ethernet|realtek|intel\(r\) ethernet|killer ethernet|usb.*ethernet') { $media = 'ethernet' }
  elseif ($adapter.PhysicalMediaType -match 'Native802_11|Wireless') { $media = 'wifi' }
  elseif ($adapter.PhysicalMediaType -match '802\.3|Ethernet') { $media = 'ethernet' }
  $result += [pscustomobject]@{
    interface_index = $ifIndex
    alias = $adapter.Name
    description = $adapter.InterfaceDescription
    ipv4 = $ip
    gateway = $gw
    mac = $mac
    metric = $metric
    media = $media
    status = [string]$adapter.Status
  }
}
$result | ConvertTo-Json -Compress -Depth 4
"""


def _run_powershell(script: str) -> str:
    completed = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            script,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=45,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
    )
    if completed.returncode != 0:
        err = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(err or f"PowerShell gagal (kode {completed.returncode})")
    return (completed.stdout or "").strip()


def discover_adapters() -> list[AdapterInfo]:
    raw = _run_powershell(_PS_SCRIPT)
    if not raw:
        return []
    data = json.loads(raw)
    if isinstance(data, dict):
        rows = [data]
    elif isinstance(data, list):
        rows = data
    else:
        return []

    adapters: list[AdapterInfo] = []
    for row in rows:
        try:
            metric_raw = row.get("metric")
            metric = int(metric_raw) if metric_raw is not None else None
            adapters.append(
                AdapterInfo(
                    interface_index=int(row["interface_index"]),
                    alias=str(row.get("alias") or ""),
                    description=str(row.get("description") or ""),
                    ipv4=str(row.get("ipv4") or ""),
                    gateway=str(row.get("gateway") or ""),
                    mac=str(row.get("mac") or "").replace("-", ":"),
                    metric=metric,
                    media=str(row.get("media") or "other"),
                    status=str(row.get("status") or "Unknown"),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue

    adapters.sort(key=lambda a: (0 if a.media == "ethernet" else 1 if a.media == "wifi" else 2, a.alias.lower()))
    return adapters
