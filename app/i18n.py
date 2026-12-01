"""Simple ID/EN strings for Darkbinary."""

from __future__ import annotations

STRINGS: dict[str, dict[str, str]] = {
    "id": {
        "app_name": "Darkbinary",
        "ready": "Siap.",
        "mode": "Mode:",
        "mode_manual": "Manual",
        "mode_auto": "Otomatis",
        "mode_perapp": "Per-app",
        "mode_soon_title": "Belum tersedia",
        "mode_soon_body": "Mode ini belum tersedia di versi ini.",
        "refresh": "Refresh",
        "revert": "Pulihkan default",
        "settings": "Pengaturan",
        "check_update": "Cek update",
        "save_label": "Simpan label",
        "use_primary": "Pakai ini sebagai utama",
        "adapter_empty": "Adapter kosong",
        "adapter_empty_hint": "Aktifkan koneksi dengan gateway IPv4.",
        "health_checking": "Health: memperbarui…",
        "health_idle": "Health: —",
        "metric": "Metric Windows: {value}",
        "admin_on": "Mode administrator",
        "admin_off": "Mode administrator diperlukan untuk mengubah mode router",

        "links_detected": "Tautan terdeteksi: {count}",
        "links_none": "Tidak ada tautan aktif dengan gateway IPv4.",
        "loading_adapters": "Memuat tautan…",
        "menu_file": "File",
        "menu_refresh": "Refresh tautan",
        "menu_revert": "Pulihkan default Windows",
        "menu_exit": "Keluar",
        "menu_view": "Tampilan",
        "menu_settings": "Pengaturan…",
        "menu_settings_folder": "Buka folder pengaturan…",
        "menu_help": "Bantuan",
        "menu_howto": "Cara pakai…",
        "menu_updates": "Periksa pembaruan…",
        "menu_about": "Tentang Darkbinary",
        "settings_title": "Pengaturan — Darkbinary",
        "settings_heading": "Pengaturan",
        "appearance": "Tampilan",
        "dark": "Gelap",
        "light": "Terang",
        "theme_color": "Tema warna",
        "language": "Bahasa",
        "lang_id": "Indonesia",
        "lang_en": "English",
        "monitor": "Monitor",
        "potato": "Potato Mode (ping lebih jarang)",
        "ping_targets": "Target ping (pisah koma)",
        "updates": "Pembaruan",
        "check_updates_start": "Cek pembaruan saat mulai",
        "open_settings_folder": "Buka folder pengaturan",
        "save": "Simpan",
        "cancel": "Batal",
        "settings_done": "Selesai",
        "howto_title": "Cara pakai — Darkbinary",
        "default_lan": "Router LAN {index}",
        "default_wifi": "Router Wi-Fi {index}",

        "about_title": "Tentang Darkbinary",
        "about_body": (
            "Darkbinary\n"
            "Versi {version}\n\n"
            "Aplikasi desktop Windows untuk memantau beberapa tautan internet "
            "dan memilih jalur utama secara manual.\n\n"
            "Bagian dari rangkaian perangkat lunak Dark-StarFace "
            "(bersama Darklyra dan DarkAstra).\n\n"
            "Fitur: monitor tautan, deteksi ISP (ASN), failover otomatis, "
            "launcher per-app, prioritas metric, tray, dan pemulihan default.\n\n"
            "Repositori: https://github.com/{repo}\n"
            "Lisensi: MIT"
        ),
        "need_admin_title": "Mode administrator diperlukan",
        "need_admin_body": (
            "Mengubah rute default membutuhkan Mode administrator.\n\n"
            "Klik chip “buka sebagai Admin” di pojok kanan, "
            "pakai Start Menu “Darkbinary (Admin)”, "
            "atau “Buka Darkbinary (Admin).bat” "
            "(elevate Darkbinary.exe agar icon UAC benar)."
        ),
        "confirm_primary_title": "Konfirmasi jalur utama",
        "confirm_primary_body": (
            "Jadikan “{label}” sebagai jalur utama?\n\n"
            "Adapter: {alias}\nIP: {ip}\n\n"
            "Interface metric akan diprioritaskan untuk tautan ini."
        ),
        "revert_title": "Pulihkan default",
        "revert_body": "Kembalikan InterfaceMetric seperti saat Darkbinary dimulai?",
        "no_snapshot": "Belum ada snapshot metric dari saat aplikasi dimulai.",
        "label_saved": "Label “{label}” tersimpan.",
        "settings_saved": "Pengaturan disimpan",
        "howto_body": (
            "Cara pakai Darkbinary\n\n"
            "1. Aktifkan dua koneksi internet di PC (misalnya LAN + Wi‑Fi).\n"
            "   Pastikan masing-masing punya gateway IPv4 sendiri.\n\n"
            "2. Buka Darkbinary.\n"
            "   • Monitor & label: tidak wajib administrator\n"
            "   • Ubah jalur utama / pulihkan default: Mode administrator\n\n"
            "3. Di setiap kartu tautan:\n"
            "   • Default: Router LAN 1 / Router Wi-Fi 1 (bisa diganti)\n"
            "   • Provider/logo mengikuti ISP jaringanmu (ASN), bukan setup orang lain\n"
            "   • Pantau latency, jitter, dan packet loss\n\n"
            "4. Mode:\n"
            "   • Manual — pilih jalur utama sendiri\n"
            "   • Otomatis — failover jika tautan utama jelek\n"
            "   • Per-app — set jalur lalu jalankan .exe lewat tautan itu\n\n"
            "5. Pembaruan:\n"
            "   Bantuan → Periksa pembaruan (unduh dari GitHub Releases)\n\n"
            "Catatan: Darkbinary memprioritaskan jalur, bukan menggabungkan "
            "bandwidth menjadi satu stream (bukan true bonding)."
        ),
        "provider_unknown": "Penyedia lain",
        "media_lan": "LAN",
        "media_wifi": "Wi‑Fi",
        "default_lan": "Tautan LAN",
        "default_wifi": "Tautan Wi‑Fi",
        "default_other": "Tautan {index}",
    },
    "en": {
        "app_name": "Darkbinary",
        "ready": "Ready.",
        "mode": "Mode:",
        "mode_manual": "Manual",
        "mode_auto": "Automatic",
        "mode_perapp": "Per-app",
        "mode_soon_title": "Not available yet",
        "mode_soon_body": "This mode is not available in this build.",
        "refresh": "Refresh",
        "revert": "Restore defaults",
        "settings": "Settings",
        "check_update": "Check update",
        "save_label": "Save label",
        "use_primary": "Use as primary",
        "adapter_empty": "No adapter",
        "adapter_empty_hint": "Enable a connection with an IPv4 gateway.",
        "health_checking": "Health: updating…",
        "health_idle": "Health: —",
        "metric": "Windows metric: {value}",
        "admin_on": "Administrator mode",
        "admin_off": "Administrator mode required to change router mode",

        "links_detected": "Links detected: {count}",
        "links_none": "No active links with an IPv4 gateway.",
        "loading_adapters": "Loading links…",
        "menu_file": "File",
        "menu_refresh": "Refresh links",
        "menu_revert": "Restore Windows defaults",
        "menu_exit": "Exit",
        "menu_view": "View",
        "menu_settings": "Settings…",
        "menu_settings_folder": "Open settings folder…",
        "menu_help": "Help",
        "menu_howto": "How to use…",
        "menu_updates": "Check for updates…",
        "menu_about": "About Darkbinary",
        "settings_title": "Settings — Darkbinary",
        "settings_heading": "Settings",
        "appearance": "Appearance",
        "dark": "Dark",
        "light": "Light",
        "theme_color": "Color theme",
        "language": "Language",
        "lang_id": "Indonesian",
        "lang_en": "English",
        "monitor": "Monitor",
        "potato": "Potato Mode (slower pings)",
        "ping_targets": "Ping targets (comma-separated)",
        "updates": "Updates",
        "check_updates_start": "Check for updates on startup",
        "open_settings_folder": "Open settings folder",
        "save": "Save",
        "cancel": "Cancel",
        "settings_done": "Done",
        "howto_title": "How to use — Darkbinary",
        "default_lan": "LAN Router {index}",
        "default_wifi": "Wi-Fi Router {index}",

        "about_title": "About Darkbinary",
        "about_body": (
            "Darkbinary\n"
            "Version {version}\n\n"
            "A Windows desktop app to monitor multiple internet links "
            "and manually choose the primary path.\n\n"
            "Part of the Dark-StarFace software family "
            "(alongside Darklyra and DarkAstra).\n\n"
            "Features: link monitoring, ISP detection (ASN), automatic failover, "
            "per-app launcher, metric priority, tray, and restore defaults.\n\n"
            "Repository: https://github.com/{repo}\n"
            "License: MIT"
        ),
        "need_admin_title": "Administrator mode required",
        "need_admin_body": (
            "Changing the default route requires Administrator mode.\n\n"
            "Click the “open as Admin” chip, use Start Menu “Darkbinary (Admin)”, "
            "or “Buka Darkbinary (Admin).bat” "
            "(elevates Darkbinary.exe so the UAC icon is correct)."
        ),
        "confirm_primary_title": "Confirm primary link",
        "confirm_primary_body": (
            "Make “{label}” the primary path?\n\n"
            "Adapter: {alias}\nIP: {ip}\n\n"
            "Interface metric will prioritize this link."
        ),
        "revert_title": "Restore defaults",
        "revert_body": "Restore InterfaceMetric values from when Darkbinary started?",
        "no_snapshot": "No metric snapshot is available from app start.",
        "label_saved": "Label “{label}” saved.",
        "settings_saved": "Settings saved",
        "howto_body": (
            "How to use Darkbinary\n\n"
            "1. Enable two internet connections on the PC (e.g. LAN + Wi‑Fi).\n"
            "   Each needs its own IPv4 gateway.\n\n"
            "2. Open Darkbinary.\n"
            "   • Monitor & labels: administrator not required\n"
            "   • Change primary path / restore defaults: Administrator mode\n\n"
            "3. On each link card:\n"
            "   • Defaults: LAN Router 1 / Wi-Fi Router 1 (editable)\n"
            "   • Provider/logo follows your network ISP (ASN), not someone else’s setup\n"
            "   • Watch latency, jitter, and packet loss\n\n"
            "4. Modes:\n"
            "   • Manual — choose the primary path yourself\n"
            "   • Automatic — failover when the primary link degrades\n"
            "   • Per-app — set a path, then launch an .exe on that link\n\n"
            "5. Updates:\n"
            "   Help → Check for updates (download from GitHub Releases)\n\n"
            "Note: Darkbinary prioritizes a path; it does not bond bandwidth "
            "into a single TCP stream."
        ),
        "provider_unknown": "Other provider",
        "media_lan": "LAN",
        "media_wifi": "Wi‑Fi",
        "default_lan": "LAN link",
        "default_wifi": "Wi‑Fi link",
        "default_other": "Link {index}",
    },
}


def t(key: str, lang: str = "id", **kwargs: object) -> str:
    pack = STRINGS.get(lang) or STRINGS["id"]
    text = pack.get(key) or STRINGS["id"].get(key) or key
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, ValueError):
            return text
    return text
