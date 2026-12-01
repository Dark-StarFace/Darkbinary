# Rencana App — Darkbinary

## Nama kerja

- **Darkbinary** (folder & brand sementara)
- Alternatif nanti: TwinPipe, DualPath, NetSplit, DuaKabel, LinkTwin

Jangan rename massal sebelum MVP jalan.

## Masalah

Pemakai punya **dua ISP fisik** di PC yang sama (dua adapter: LAN Indihome + LAN/USB-LAN MyRepublic, atau satu LAN + satu WiFi FWA).

Tanpa tool:

- Windows biasanya cuma pakai **satu default route** (yang metric-nya menang).
- ISP kedua “menganggur” → rugi langganan.
- Gamer ingin **split peran**: bandwidth vs stabilitas.

## Solusi yang ditargetkan (produk)

App desktop Windows (Admin optional/wajib tergantung fitur) yang:

1. Mengenali dua (atau lebih) adapter aktif + ISP/label kustom.
2. Mengukur kesehatan tiap link: latency, jitter, packet loss, throughput kasar.
3. Menjalankan **policy**:
   - Auto failover / pilih link terbaik untuk default route.
   - Aturan per-aplikasi (process → adapter/ISP).
4. UI sederhana ala “mode HP”: Auto / Per-app / Manual.

## Persona

- **Namikaze + kawan gamer**: PC/laptop Windows, main Valorant/Steam, spek bisa kentang.
- Setup rumah: Indihome optic (stabil, kecil) + FWA MyRepublic (kencang, jitter lebih liar).
- Tidak mau hafal ForceBindIP / route command tiap hari.

## Prinsip desain

1. **Jujur soal limit Windows** — jangan klaim “bonding penuh” kalau yang ada cuma failover + bind.
2. **Aman untuk game** — Valorant/Vanguard sensitif; hindari inject yang mencurigakan di MVP.
3. **Recycle-bin mindset untuk network** — aksi berbahaya (hapus route, ganti metric) harus bisa di-revert 1 klik (“Pulihkan default Windows”).
4. **Potato-friendly** — monitor ringan, interval bisa dilonggarkan.
5. UI bahasa Indonesia dulu (opsional EN belakangan, pola Darklyra i18n boleh ditiru nanti).

## Arsitektur kasar (target)

```
┌─────────────────────────────────────────┐
│  Darkbinary UI (Python GUI / CustomTkinter│
│  atau PySide — pilih di MVP)             │
├─────────────────────────────────────────┤
│  Policy Engine                           │
│  - profiles (Auto / Manual / Per-app)    │
│  - rules: process.exe → adapter_id       │
├─────────────────────────────────────────┤
│  Health Monitor                          │
│  - ping/jitter ke target (1.1.1.1, dll)  │
│  - interface up/down                     │
├─────────────────────────────────────────┤
│  Windows Net Backend                     │
│  - adapter enum (Get-NetAdapter / IP API)│
│  - interface metric / default route      │
│  - per-app bind (fase 2)                 │
└─────────────────────────────────────────┘
```

Hardware dual-WAN router **bukan kompetitor yang dilawan** — Darkbinary untuk “tanpa beli router dulu / kontrol per-PC”. Kalau user sudah punya Omada/GL.iNet dual-WAN, app bisa jadi pelengkap atau mode read-only.

## Roadmap

| Fase | Isi | Sukses kalau |
|---|---|---|
| **0 — Dokumen** (sekarang) | README + spek + riset | Agent baru bisa mulai tanpa tanya ulang visi |
| **1 — MVP Monitor + Manual** | Deteksi 2 adapter, label ISP, ganti default route / metric, health ping | User bisa paksa “semua lewat Indihome” atau “semua lewat MyRepublic” 1 klik |
| **2 — Auto** | Failover + skor stabilitas | Putus FWA → otomatis ke Indihome (atau sebaliknya) dalam hitungan detik |
| **3 — Per-app (hati-hati)** | Rule Steam → FWA, Valorant → Optic | Traffic process terikat adapter; game tidak ban / tidak putus aneh |
| **4 — Polish** | Tray icon, profil, startup, installer | Layak dibagi ke temen |

## Out of scope (sengaja)

- Bonding true (gabung 20+100 jadi ~120 Mbps satu TCP stream) — itu ranah Speedify / multipath VPN / router khusus.
- iOS/Android app.
- Mengelola router Indihome/MyRepublic lewat TR-069.
- VPN komersial bawaan berbayar.

## Pertanyaan terbuka (agent boleh tanya user saat build)

1. Kedua ISP masuk PC lewat apa? (2× kabel LAN ke motherboard? 1 LAN + 1 WiFi? USB Ethernet?)
2. Stack GUI: CustomTkinter (mirip Darklyra) atau yang lain?
3. Apakah boleh minta **Run as Administrator** sejak awal?
4. Anti-cheat: Valorant wajib aman → prefer solusi tanpa DLL inject dulu.
