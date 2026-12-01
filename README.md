# Dual Link

Aplikasi Windows untuk memakai **dua koneksi internet** (contoh: Indihome LAN + MyRepublic WiFi) dengan monitor kesehatan link dan pilih ISP utama 1 klik.

**Status:** MVP Fase 1 — monitor + label + Manual metric + Revert.  
Mode Otomatis & Per-app: fase berikutnya (belum diimplementasi).

## Kasus pengguna

- Indihome kabel optic ~20 Mbps → latency/jitter lebih stabil (cocok game).
- MyRepublic Air FWA ~100 Mbps → bandwidth besar (cocok download/update Steam).
- Setup saat ini yang didukung baik: **1 LAN + 1 WiFi** (keduanya harus punya gateway IPv4).

## Mode

| Mode | Status |
|---|---|
| **Manual** | MVP — kunci semua traffic default ke satu ISP via interface metric |
| **Otomatis** | Menyusul — failover / skor stabilitas |
| **Per-app** | Menyusul — hati-hati anti-cheat |

## Cara jalanin (Windows)

1. Pastikan Python 3.11+ terpasang.
2. Double-click `Buka Dual Link.bat`  
   (atau: `python -m pip install -r requirements.txt` lalu `python app/main.py`)
3. Untuk **Pakai ini sebagai utama** / **Pulihkan default**: klik kanan bat → **Run as administrator**.

Label ISP tersimpan di `%LOCALAPPDATA%\DualLink\settings.json`.

## Fitur MVP

- Deteksi adapter Up yang punya gateway
- Label kustom (default hint: Ethernet → Indihome Optic, WiFi → MyRepublic Air)
- Health: latency / jitter / loss (ping `-S` source IP)
- Set interface metric + log aksi
- Revert ke snapshot metric saat app start
- Deteksi Admin; tanpa Admin UI tetap hidup, aksi route ditolak jelas

## Struktur

```
Dual Link/
  app/
    main.py
    ui/
    net/
    storage/
  requirements.txt
  Buka Dual Link.bat
  Spek MVP.md
  Rencana App.md
  Riset/
  Referensi/
```

## Catatan jujur

Ini **bukan** bonding 20+100 Mbps jadi satu stream. Dual Link mengalihkan / memprioritaskan jalur Windows. True bonding = router dual-WAN / multipath VPN.

Lihat `Spek MVP.md` dan `Riset/Teknis Windows.md` sebelum menambah fitur dalam.
