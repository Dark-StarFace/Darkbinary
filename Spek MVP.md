# Spek MVP — Darkbinary (Fase 1)

Bangun **hanya** ini dulu. Jangan loncat ke per-app routing sebelum Manual + Monitor stabil.

## Tujuan MVP

User dengan 2 adapter internet bisa:

1. Melihat kedua link hidup + label kustom (Indihome / MyRepublic).
2. Mengukur latency/jitter kasar tiap link.
3. Mengunci **seluruh** traffic default ke salah satu link (Manual).
4. Mengembalikan pengaturan Windows ke semula (Revert).

## User stories

- Sebagai gamer, saya ingin 1 klik “Pakai Indihome saja” sebelum mabar Valorant.
- Sebagai downloader, saya ingin 1 klik “Pakai MyRepublic saja” sebelum update Steam.
- Sebagai user awam, saya ingin tombol “Pulihkan default” kalau internet aneh setelah coba-coba.

## Fitur wajib

### 1. Adapter discovery

- Enumerasi interface IPv4 yang **Up** dan punya gateway (atau default route candidate).
- Tampilkan: nama Windows, deskripsi, IP, gateway, MAC singkat, status.
- User bisa **rename label**: `Indihome Optic`, `MyRepublic Air`.
- Simpan label ke `%LOCALAPPDATA%\Darkbinary\settings.json`.

### 2. Health check

- Ping berkala ke target konfigurabel (default `1.1.1.1` dan `8.8.8.8`, atau gateway).
- Tampilkan: latency ms, jitter kasar, loss %, status Baik/Lemah/Mati.
- Interval default 3–5 detik; bisa diperlambat (Potato Mode).

### 3. Manual route control

- Set **interface metric** (atau default route) supaya satu adapter menang.
- Konfirmasi sebelum ubah.
- Log aksi (timestamp + perintah yang dijalankan).
- **Revert**: kembalikan metric/route seperti snapshot saat app start (atau backup eksplisit).

### 4. UI minimal

- Window utama: 2 kartu adapter + skor health.
- Tombol: `Pakai ini sebagai utama`, `Pulihkan default`, `Refresh`.
- Mode selector (disabled/gray untuk Auto & Per-app dengan teks “Fase berikutnya”).
- Bahasa Indonesia.

### 5. Privilege

- Deteksi apakah proses Admin.
- Kalau bukan Admin dan user klik ubah route → prompt jelas: “Fitur ini butuh Run as Administrator”.

## Non-fitur di MVP (tolak dulu)

- Per-app binding (Steam/Valorant) — Fase 3.
- Load balance pecah session / bonding.
- Installer MSI / autostart — boleh belakangan.
- System tray — opsional kalau sisa waktu.
- Support >2 WAN — desain data model boleh list, UI fokus 2 dulu.

## Stack usulan (boleh diganti agent dengan alasan)

| Layer | Usulan |
|---|---|
| Bahasa | Python 3.11+ |
| GUI | CustomTkinter (konsisten ekosistem tools Cursor user) |
| Net info | `psutil` + subprocess `Get-NetIPConfiguration` / `route print` / WinAPI |
| Ubah metric | PowerShell `Set-NetIPInterface -InterfaceMetric` (butuh Admin) |
| Packing nanti | PyInstaller (pola Darklyra) |

## Struktur folder kode (saat mulai build)

```
Darkbinary/
  README.md
  Rencana App.md
  Spek MVP.md
  Riset/
  Referensi/
  app/                 ← buat saat coding
    main.py
    ui/
    net/
    storage/
  requirements.txt
  Buka Darkbinary.bat
```

## Kriteria selesai MVP

- [ ] PC dengan 2 adapter: keduanya terdeteksi dan bisa dilabeli
- [ ] Health ping jalan tanpa crash kalau salah satu putus
- [ ] “Pakai sebagai utama” benar-benar memindahkan default path (verifikasi: traceroute / ipconfig / tes download)
- [ ] Revert mengembalikan perilaku awal
- [ ] Tanpa Admin: UI tidak korup; aksi ubah ditolak dengan pesan jelas
- [ ] README cara pakai singkat (colok 2 kabel / pastikan 2 gateway)

## Tes manual yang harus didokumentasikan agent

1. Cabut kabel ISP A → health jadi Mati, Manual ke B tetap jalan.
2. Set utama A → `ping` / speedtest keluar via A (cek IP publik kalau perlu).
3. Revert → metric kembali.
4. Satu adapter saja → app tidak error; mode Manual tetap usable.
