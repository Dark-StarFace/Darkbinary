# Darkbinary

<p align="center">
  <img src="assets/app_icon.png" alt="Darkbinary" width="72" height="72" />
</p>

<p align="center">
  <strong>Two ISPs. One click to pick the path that wins.</strong><br/>
  Monitor LAN + Wi‑Fi, score health, fail over automatically, or launch an app on the link you choose.
</p>

<p align="center">
  <a href="https://github.com/Dark-StarFace/Darkbinary/releases/latest"><img src="https://img.shields.io/badge/download-v0.3.4-0D9488?style=for-the-badge" alt="Download v0.3.4" /></a>
  <img src="https://img.shields.io/badge/platform-Windows-1E293B?style=for-the-badge" alt="Windows" />
  <img src="https://img.shields.io/badge/license-MIT-3B82F6?style=for-the-badge" alt="MIT" />
</p>

<p align="center">
  <a href="https://github.com/Dark-StarFace/Darkbinary/releases/latest"><strong>Download portable →</strong></a>
  ·
  <a href="docs/CHANGELOG.md">Changelog</a>
  ·
  Sibling of <a href="https://github.com/Dark-StarFace/darklyra">Darklyra</a> &amp; <a href="https://github.com/Dark-StarFace/DarkAstra">DarkAstra</a>
</p>

---

## Why Darkbinary?

| You have… | You want… | Darkbinary does… |
|-----------|-----------|------------------|
| Fiber + FWA / dual NIC | Game on the stable link, download on the fat one | **1-click primary path** (Windows interface metric) |
| Flaky Wi‑Fi | Survive dropouts | **Automatic failover** with score + cooldown |
| Steam / browser / Discord | App on a preferred link | **Per-app rules** (save & relaunch) |

Provider logos follow **your** network (public IP + ASN) — not someone else’s home setup.

Runs offline after install. MIT. Not true bonding (one TCP stream ≠ sum of both links).

---

## What’s in v0.3

- Manual / Automatic / Per-app modes  
- Latency sparkline (ms scale, green↓ / red↑) · link score · light speed check  
- Tray quick-switch · health history (~24 h) · Start Menu + Admin elevate  
- In-app updates from GitHub Releases  

Full notes: [docs/CHANGELOG.md](docs/CHANGELOG.md)  
*(Patches = quiet fixes · Minors = new features · Majors = read before updating — same idea as Darklyra.)*

---

## Install (Windows)

From [Releases](https://github.com/Dark-StarFace/Darkbinary/releases/latest):

| File | Use |
|------|-----|
| `Darkbinary-Portable-*.zip` | **Extract the whole folder** → run `Darkbinary\Darkbinary.exe` |

Important: do **not** double-click the `.exe` from inside the Windows ZIP preview. You need the `_internal` folder next to the exe (see `BACA_INI.txt` in the zip).

First launch creates **Start Menu** shortcuts (including **Darkbinary (Admin)** for route changes).

Later updates: **Help → Check for updates**, or tray → **Cek update…**  
- **Patch / minor** — download portable in-app (Darklyra-style)  
- **Major** — you’ll be nudged to skim the changelog first  

Settings live in `%LOCALAPPDATA%\Darkbinary` (kept across updates).

### Windows SmartScreen / Defender

Darkbinary is **not code-signed** yet, so Windows may warn on first run. That does **not** mean the file is malware.

1. Download **only** from official [GitHub Releases](https://github.com/Dark-StarFace/Darkbinary/releases).  
2. SmartScreen → **More info** → **Run anyway**.  
3. Optional: Properties → **Unblock** → Apply.

---

## Features

- Dual adapter discovery (Up + IPv4 gateway)  
- Health: latency / jitter / loss + composite score  
- ISP detect via ASN catalog + official logos (custom logo optional)  
- Profiles: Game / Download / Work  
- Export action log & health CSV · connection audit  
- Themes · Indonesian / English  

---

## Develop

```bat
python -m pip install -r requirements.txt
python darkbinary_app.py
```

Or `Buka Darkbinary.bat` / `Buka Darkbinary (Admin).bat`.

### Build portable zip

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_release.ps1
```

Output: `dist\Darkbinary\Darkbinary.exe` and `release\Darkbinary-Portable-<ver>.zip`.

---

## Layout

```
Darkbinary/
  darkbinary_app.py     # entry
  app/                  # UI, net, storage, updater
  assets/               # icon + ISP logos
  docs/                 # CHANGELOG + release notes
  scripts/              # launchers + build_release.ps1
```

---

## License

MIT — see [LICENSE](LICENSE).
