# Darkbinary

Saudara Darklyra & DarkAstra. Aplikasi Windows untuk **monitor dua ISP** dan **pilih jalur utama** 1 klik (LAN + WiFi / dual adapter).

**Status:** MVP Fase 1 (v0.2.0) — monitor + label + Manual metric + Revert + tema + in-app update.  
Mode Otomatis & Per-app: fase berikutnya.

## Kasus pengguna

- Indihome optic (LAN) → latency lebih stabil (game).
- MyRepublic Air FWA (WiFi) → bandwidth besar (download Steam).
- Setup umum: **1 LAN + 1 WiFi**, keduanya punya gateway IPv4.

## Cara jalanin

### Paling nyaman (setelah build)

- `Buka Darkbinary.bat` — monitor / label  
- `Buka Darkbinary (Admin).bat` — bisa ganti ISP utama + pulihkan default  
- Atau langsung: `dist\Darkbinary\Darkbinary.exe`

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

## Fitur MVP

- Deteksi adapter Up + gateway (LAN/WiFi)
- Label kustom (tersimpan di `%LOCALAPPDATA%\Darkbinary\`)
- Health: latency / jitter / loss
- Manual set interface metric + Revert snapshot
- Tema gelap/terang + aksen (pola Darklyra)
- Pengaturan, Cara pakai, Tentang
- In-app update dari GitHub Releases (Setup/Portable)
- Deteksi Admin

## Update untuk temen

1. Release pertama: share `Darkbinary-Portable-*.zip` atau Setup  
2. Next update: cukup **Bantuan → Periksa pembaruan** (atau tombol Cek update)  
3. App unduh asset terbaru dari [Releases](https://github.com/Dark-StarFace/Darkbinary/releases)

## Catatan jujur

Bukan bonding 20+100 jadi satu TCP stream. Darkbinary **mengalihkan / memprioritaskan** jalur Windows. True bonding = router dual-WAN / multipath VPN.

Lihat `Spek MVP.md` dan `Riset/Teknis Windows.md`.
