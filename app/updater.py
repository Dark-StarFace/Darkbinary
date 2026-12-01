"""GitHub Releases update check + download (pola Darklyra / DarkAstra)."""

from __future__ import annotations

import json
import tempfile
import urllib.request
import webbrowser
from pathlib import Path
from typing import Callable, Optional

from app import __version__

DEFAULT_REPO = "Dark-StarFace/Darkbinary"


def version_tuple(v: str) -> tuple[int, ...]:
    parts: list[int] = []
    for chunk in v.lstrip("v").replace("-", ".").split("."):
        num = ""
        for ch in chunk:
            if ch.isdigit():
                num += ch
            else:
                break
        parts.append(int(num) if num else 0)
    return tuple(parts or [0])


def _pad3(v: tuple[int, ...]) -> tuple[int, int, int]:
    nums = list(v) + [0, 0, 0]
    return int(nums[0]), int(nums[1]), int(nums[2])


def classify_bump(local: str, remote: str) -> str:
    """Return ``major`` | ``minor`` | ``patch`` (Darklyra-style semver intent)."""
    a, b = _pad3(version_tuple(local)), _pad3(version_tuple(remote))
    if b <= a:
        return "patch"
    if b[0] > a[0]:
        return "major"
    if b[1] > a[1]:
        return "minor"
    return "patch"


def fetch_latest(repo: str = DEFAULT_REPO, timeout: int = 12) -> dict:
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"Darkbinary/{__version__}",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def pick_assets(data: dict) -> tuple[str, str, str, str]:
    """Return (tag, html_url, setup_url, zip_url)."""
    tag = str(data.get("tag_name") or "").lstrip("v")
    html = str(data.get("html_url") or f"https://github.com/{DEFAULT_REPO}/releases")
    setup_url = zip_url = ""
    for asset in data.get("assets") or []:
        name = str(asset.get("name") or "").lower()
        url = str(asset.get("browser_download_url") or "")
        if name.endswith(".exe") and ("setup" in name or "installer" in name):
            setup_url = url
        elif name.endswith(".exe") and not setup_url:
            setup_url = url
        elif name.endswith(".zip") and ("portable" in name or "darkbinary" in name):
            zip_url = url
        elif name.endswith(".zip") and not zip_url:
            zip_url = url
    return tag, html, setup_url, zip_url


def download_asset(
    url: str,
    *,
    remote: str,
    progress: Optional[Callable[[int], None]] = None,
) -> Path:
    dest_dir = Path(tempfile.gettempdir()) / "DarkbinaryUpdates"
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = url.rsplit("/", 1)[-1] or f"Darkbinary-update-{remote}"
    dest = dest_dir / name

    def _hook(block_num: int, block_size: int, total: int) -> None:
        if not progress or total <= 0:
            return
        pct = min(100, int(block_num * block_size * 100 / total))
        progress(pct)

    urllib.request.urlretrieve(url, dest, reporthook=_hook)
    return dest


def open_releases(repo: str = DEFAULT_REPO) -> None:
    webbrowser.open(f"https://github.com/{repo}/releases")
