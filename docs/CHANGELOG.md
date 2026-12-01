# Changelog

All notable changes to **Darkbinary** are documented here.

## Versioning policy

| Kind | Pattern | Meaning |
|------|---------|---------|
| **Major** (`X.0.0`) | Big flow / breaking behavior | Read the notes before updating |
| **Minor** (`X.Y.0`) | New features, same overall flow | In-app update is enough (Darklyra-style) |
| **Patch** (`X.Y.Z`) | Fixes, polish, small UX | Quiet download & replace |

Prototype / early product builds use `0.x`.  
Per-release detail files under `docs/release_notes_v*.md` are kept for history; **this file is canonical**.

---

## [0.3.4] — 2026-12-01 · *patch*

- Portable packaging: ZIP contains the whole `Darkbinary\` folder + `BACA_INI.txt`
- Build checks that `encodings` is present in `base_library.zip` before shipping
- Fixes “Failed to import encodings module” when users run the `.exe` without `_internal` (e.g. from inside the ZIP window)
- Download: `Darkbinary-Portable-0.3.4.zip`

---

## [0.3.3] — 2026-12-01 · *patch*

- Tray quick switch (primary link / restore defaults)
- Saved Per-app rules (app → link), one-click run
- Clearer failover notifications (from → to + score)
- Health history (~24 h) · light speed check in score
- Start Menu + **Darkbinary (Admin)** (elevate `Darkbinary.exe`, correct UAC icon)
- Stability: missing adapter, UAC cancel, tray “Check update”
- Download: `Darkbinary-Portable-0.3.3.zip`

---

## [0.3.2] — 2026-12-01 · *patch*

- ISP detection is **ASN/network-native** (not creator defaults)
- User/creator labels never drive the logo
- Scrub brand-only saved labels back to neutral Router LAN / Wi‑Fi names

---

## [0.3.1] — 2026-12-01 · *patch*

- Sparkline crash fix (Tk reserved `_w` path)
- Safer latency plot redraw

---

## [0.3.0] — 2026-12-01 · *minor*

### What’s new

- Auto ISP logo from public IP + ASN catalog (Indonesia ISPs)
- Optional custom logo per link · admin chip
- Quick profiles: Game / Download / Work
- Link score + latency sparkline
- **Automatic** mode (failover + hysteresis + cooldown)
- Public IP per link · system tray · optional Windows startup
- Export logs / health CSV · connection audit
- Per-app launcher (set metric, then launch `.exe`)

### Downloads

- `Darkbinary-Portable-0.3.0.zip`

---

## [0.2.2] — 2026-12-01 · *patch*

- Polish & packaging fixes for friend sharing

---

## [0.2.1] — 2026-12-01 · *patch*

- App icon (galaxy / dual-link), not the Python logo

---

## [0.2.0] — 2026-12-01 · *minor*

First **Darkbinary** branded release (renamed from Dual Link).

- Themes (dark/light + accent) · Settings / How-to / About
- In-app update check from GitHub Releases
- Launchers + portable zip build
- MVP: dual adapter discover, health ping, manual metric + Revert, saved labels

### Downloads

- `Darkbinary-Portable-0.2.0.zip`

---

## Earlier notes

Individual write-ups (optional): `docs/release_notes_v*.md`.
