# Riset teknis — Darkbinary di Windows

Dokumen ini agar agent **tidak overpromise**. Update kalau ada temuan baru.

## Kenapa HP “WiFi + data” terasa otomatis

Android/iOS punya stack multipath / network scoring di level OS (WiFi Assistant, Multipath TCP di kasus terbatas, per-app VPN API, dll.).  
**Windows consumer tidak mengekspos “satu tombol bonding WiFi+LTE” yang sama** untuk app desktop biasa.

Di PC rumah dengan 2 ISP, yang realistis:

| Pendekatan | Apa yang didapat | Sulit | Risiko |
|---|---|---|---|
| Interface metric / default route | Satu ISP “menang” untuk hampir semua app | Mudah | Rendah |
| Failover otomatis ganti metric | Mirip auto HP (pilih yang hidup/stabil) | Sedang | Rendah |
| ForceBindIP / bind socket ke interface | Per-app kasar | Sedang | Sedang (app modern kadang ignore) |
| WinDivert / WFP / driver filter | Routing granular | Sulit | Tinggi (driver, signature, anti-cheat) |
| VPN multipath (Speedify-like) | Bonding / split tunnel via VPN | Sulit + infra | Sedang |
| Router dual-WAN hardware | Paling stabil whole-home | Beli duit | Rendah di PC |

## Setup fisik yang diasumsikan user

Contoh ideal:

- NIC 1 → ONT/router Indihome (LAN)
- NIC 2 → router MyRepublic Air (LAN atau USB-Ethernet / WiFi ke SSID FWA)

Syarat penting:

- Kedua sisi kasih **DHCP + gateway berbeda**.
- Hindari 2 DHCP di satu broadcast domain yang bentrok.
- Kalau keduanya WiFi ke AP berbeda, metric Windows sering “nakal” — LAN+LAN lebih mudah dikontrol.

## Fase 1 (MVP) — rekomendasi teknis

### Deteksi adapter

- PowerShell: `Get-NetIPConfiguration`, `Get-NetRoute -DestinationPrefix 0.0.0.0/0`
- Atau API: IP Helper (`GetAdaptersAddresses`)
- Catat: `InterfaceIndex`, `InterfaceMetric`, `NextHop` (gateway)

### Ganti “ISP utama”

Cara paling aman & umum:

```powershell
# Turunkan metric = lebih diprioritaskan (angka kecil menang)
Set-NetIPInterface -InterfaceIndex <IDX_UTAMA> -InterfaceMetric 10
Set-NetIPInterface -InterfaceIndex <IDX_CADANGAN> -InterfaceMetric 50
```

Alternatif: manipulasi `route` default — lebih raw, gampang rusak; prefer metric.

### Health score (sederhana)

Untuk tiap adapter (bind ping ke interface jika memungkinkan):

- RTT rata-rata
- Jitter = stdev RTT
- Loss %
- Skor contoh: `score = w1*(1000/rtt) + w2*(100/jitter) + w3*(100-loss)` — tunable

Ping dari interface spesifik di Windows:

```text
ping -S <source_ip> 1.1.1.1
```

## Fase 2 — Auto

- Loop monitor → jika score utama jelek / interface down → tukar metric.
- Hysteresis wajib (jangan flop-flop tiap 2 detik).
- Cooldown 10–30 detik setelah switch.
- Notifikasi tray: “Failover ke Indihome”.

## Fase 3 — Per-app (yang user idamkan)

Contoh desire:

- `Steam.exe` (+ child download) → MyRepublic (bandwidth)
- `VALORANT-Win64-Shipping.exe` / Riot Client → Indihome (latency)

### Opsi A — ForceBindIP / bind launch

- Launch process dengan binding ke IP lokal adapter tertentu.
- Kelemahan: child process, updater, Easy Anti-Cheat/Vanguard, app yang bind 0.0.0.0 sendiri.
- Cocok eksperimen untuk Steam/browser; **ragu untuk Valorant**.

### Opsi B — Windows Filtering Platform (WFP)

- Rules berdasarkan path process → redirect ke interface.
- Butuh privilege + pemahaman callout; complexity tinggi.
- Lebih “benar” jangka panjang, tapi bukan MVP.

### Opsi C — Proxy/TUN lokal per app

- App disuruh lewat proxy lokal yang keluar via ISP X.
- Banyak game **tidak** hormati proxy sistem; UDP game sering lolos.

### Opsi D — Router dual-WAN + policy route by IP/port

- PC tetap “bodoh”; router yang pintar.
- Darkbinary nanti bisa cuma **dashboard rekomendasi** (“untuk Valorant pakai port/IP ini”).

**Rekomendasi produk:**  
Fase 3 mulai dari **launcher berlabel** (start Steam bound ke FWA) + dokumentasi jujur. Valorant: uji hati-hati; default saran “pakai Manual Indihome saat mabar” kalau bind bermasalah.

## Anti-cheat & keamanan

- Valorant **Vanguard** sensitif terhadap kernel driver / inject.
- Jangan ship WinDivert/driver di MVP.
- Jangan inject DLL ke game.
- Prefer ubah routing OS / launch parameter / metric.

## Tools & referensi terkait (bukan untuk di-copy buta)

| Nama | Relevansi |
|---|---|
| ForceBindIP | Bind process ke NIC |
| SoftEther / Speedify | Bonding via VPN (filosofi berbeda) |
| GlueNet / dual WAN OpenWrt | Solusi router |
| Windows `Set-NetIPInterface` | Inti MVP |
| `Get-NetTCPConnection` + process | Audit “app ini keluar via IP mana” (debug) |

Simpan link berguna di `Referensi/Links.md`.

## Definisi sukses teknis vs marketing

| Klaim marketing berbahaya | Klaim yang boleh |
|---|---|
| “Gabung 120 Mbps jadi satu” | “Pilih & alihkan ISP; pakai keduanya untuk peran berbeda” |
| “Persis WiFi+data HP” | “Failover & prioritas mirip auto-switch HP” |
| “100% Valorant ke Indihome dijamin” | “Usaha per-app; fallback mode Manual saat kompetitif” |
