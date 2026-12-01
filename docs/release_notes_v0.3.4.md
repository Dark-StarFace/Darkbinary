# Darkbinary v0.3.4 · patch

Canonical notes: [CHANGELOG.md](CHANGELOG.md).

**Fix:** “Failed to import encodings module” when the portable `.exe` is run without its `_internal` folder (common if opened from inside the Windows ZIP window).

- ZIP now packs the whole `Darkbinary\` folder + `BACA_INI.txt`
- Build verifies `encodings` inside `base_library.zip` before shipping

**Download:** `Darkbinary-Portable-0.3.4.zip`  
Extract fully → run `Darkbinary\Darkbinary.exe`
