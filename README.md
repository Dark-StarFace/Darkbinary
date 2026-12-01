# Darkbinary

Saudara Darklyra & DarkAstra. Aplikasi Windows untuk **monitor dua ISP** dan **pilih jalur utama** 1 klik (LAN + WiFi / dual adapter).

**Status:** v0.3.3 — Manual / Otomatis / Per-app, deteksi ISP (ASN), tray switch, riwayat health, speed check, Start Menu.

## Kasus pengguna

- Satu tautan lebih stabil (game) · tautan lain lebih kencang (download)
- Setup umum: **1 LAN + 1 WiFi**, keduanya punya gateway IPv4
- Netral: logo/provider mengikuti jaringan **user**, bukan setup pembuat app

## Cara jalanin

### Portable (release)

1. Unpack `Darkbinary-Portable-0.3.3.zip`
2. Jalankan `Darkbinary.exe`
3. Start Menu terisi otomatis (termasuk **Darkbinary (Admin)**)

### Lokal

- `Buka Darkbinary.bat` — monitor / label  
- `Buka Darkbinary (Admin).bat` — elevate `Darkbinary.exe` (icon UAC benar)  
- Atau: `dist\Darkbinary\Darkbinary.exe`

### Dev

```bat
python -m pip install -r requirements.txt
python darkbinary_app.py
```

### Build exe + portable zip

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_release.ps1
```

Hasil: `dist\Darkbinary\Darkbinary.exe` dan `release\Darkbinary-Portable-<ver>.zip`.

## Fitur

- Deteksi adapter + health (latency / jitter / loss) + skor
- Sparkline latency (skala ms, hijau turun / merah naik)
- Deteksi ISP via public IP + ASN + logo resmi
- Mode Manual, Otomatis (failover), Per-app (aturan tersimpan)
- Tray: ganti jalur / revert / cek update
- Riwayat health ~24 jam · speed check ringan
- Export log · audit koneksi · update dari GitHub Releases

## Lisensi

MIT — lihat `LICENSE`.
