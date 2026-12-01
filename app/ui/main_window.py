from __future__ import annotations

import os
import subprocess
import threading
import tkinter as tk
import urllib.error
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import messagebox
from typing import Callable, Optional

import customtkinter as ctk

from app import __version__, read_version
from app.net.adapters import AdapterInfo, discover_adapters
from app.net.health import HealthResult, check_adapter_health
from app.net.privilege import is_admin
from app.net.routes import MetricSnapshot, apply_primary, capture_metrics, restore_metrics
from app.storage.settings import SettingsStore, app_dir
from app.themes import (
    DEFAULT_APPEARANCE,
    DEFAULT_THEME,
    THEME_IDS,
    THEME_LABELS,
    ThemeColors,
    resolve_theme,
)
from app.updater import (
    DEFAULT_REPO,
    download_asset,
    fetch_latest,
    open_releases,
    pick_assets,
    version_tuple,
)

HOW_TO_TEXT = """Cara pakai Darkbinary (MVP Manual)

1. Colok / aktifkan dua koneksi internet di PC
   - Contoh: USB LAN (Indihome) + WiFi (MyRepublic FWA)
   - Keduanya harus punya gateway IPv4 sendiri

2. Buka Darkbinary
   - Monitor & label: boleh tanpa Admin
   - Ganti ISP utama / Pulihkan default: Run as Administrator

3. Di kartu adapter
   - Ganti label (mis. Indihome Optic) → Simpan label
   - Lihat health: latency, jitter, loss

4. Manual
   - Klik "Pakai ini sebagai utama" sebelum game / download
   - Metric Windows diganti agar adapter itu menang
   - "Pulihkan default" mengembalikan snapshot saat app start

5. Update
   - Bantuan → Periksa pembaruan
   - Teman cukup unduh update dari in-app (Setup/Portable di GitHub Releases)

Bukan bonding 20+100 Mbps jadi satu stream.
Darkbinary mengalihkan / memprioritaskan jalur Windows.
"""

ABOUT_TEXT = """Darkbinary v{version}

Saudara dari Darklyra & DarkAstra.
Monitor dua ISP + pilih jalur utama (Manual) di Windows.

Mode Otomatis & Per-app: fase berikutnya.
Repo: https://github.com/{repo}
"""


class AdapterCard(ctk.CTkFrame):
    def __init__(
        self,
        master,
        colors: ThemeColors,
        on_set_primary: Callable[[AdapterInfo], None],
        on_rename: Callable[[AdapterInfo, str], None],
        **kwargs,
    ) -> None:
        super().__init__(master, corner_radius=14, fg_color=colors["panel"], border_width=1, border_color=colors["border"], **kwargs)
        self.colors = colors
        self.adapter: AdapterInfo | None = None
        self.on_set_primary = on_set_primary
        self.on_rename = on_rename

        self.label_var = ctk.StringVar(value="—")
        self.meta_var = ctk.StringVar(value="Belum ada data adapter")
        self.health_var = ctk.StringVar(value="Health: …")
        self.metric_var = ctk.StringVar(value="Metric: —")

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(14, 6))

        self.title = ctk.CTkEntry(
            top,
            textvariable=self.label_var,
            font=ctk.CTkFont(size=18, weight="bold"),
            fg_color=colors["panel2"],
            border_color=colors["border"],
            text_color=colors["text"],
        )
        self.title.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.save_btn = ctk.CTkButton(
            top,
            text="Simpan label",
            width=110,
            fg_color=colors["teal"],
            hover_color=colors["teal_hover"],
            command=self._save_label,
        )
        self.save_btn.pack(side="right")

        self.meta_lbl = ctk.CTkLabel(
            self, textvariable=self.meta_var, justify="left", anchor="w", text_color=colors["muted"]
        )
        self.meta_lbl.pack(fill="x", padx=14, pady=(0, 4))
        self.health_label = ctk.CTkLabel(
            self,
            textvariable=self.health_var,
            justify="left",
            anchor="w",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=colors["muted"],
        )
        self.health_label.pack(fill="x", padx=14, pady=(0, 2))
        self.metric_lbl = ctk.CTkLabel(
            self, textvariable=self.metric_var, justify="left", anchor="w", text_color=colors["muted"]
        )
        self.metric_lbl.pack(fill="x", padx=14, pady=(0, 10))

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=14, pady=(0, 14))
        self.primary_btn = ctk.CTkButton(
            actions,
            text="Pakai ini sebagai utama",
            fg_color=colors["teal_deep"],
            hover_color=colors["teal_hover"],
            command=self._set_primary,
        )
        self.primary_btn.pack(side="left")

    def apply_colors(self, colors: ThemeColors) -> None:
        self.colors = colors
        self.configure(fg_color=colors["panel"], border_color=colors["border"])
        self.title.configure(fg_color=colors["panel2"], border_color=colors["border"], text_color=colors["text"])
        self.save_btn.configure(fg_color=colors["teal"], hover_color=colors["teal_hover"])
        self.meta_lbl.configure(text_color=colors["muted"])
        self.metric_lbl.configure(text_color=colors["muted"])
        self.primary_btn.configure(fg_color=colors["teal_deep"], hover_color=colors["teal_hover"])

    def _save_label(self) -> None:
        if self.adapter:
            self.on_rename(self.adapter, self.label_var.get())

    def _set_primary(self) -> None:
        if self.adapter:
            self.on_set_primary(self.adapter)

    def bind_adapter(self, adapter: AdapterInfo, label: str) -> None:
        self.adapter = adapter
        self.label_var.set(label)
        media = {"ethernet": "LAN", "wifi": "WiFi"}.get(adapter.media, adapter.media)
        mac = adapter.mac[-8:] if adapter.mac else "—"
        self.meta_var.set(
            f"{media} · {adapter.alias}\n"
            f"{adapter.description}\n"
            f"IP {adapter.ipv4}  ·  GW {adapter.gateway}  ·  MAC …{mac}"
        )
        self.metric_var.set(f"Metric Windows: {adapter.metric if adapter.metric is not None else '—'}")
        self.primary_btn.configure(state="normal")

    def clear(self) -> None:
        self.adapter = None
        self.label_var.set("Adapter kosong")
        self.meta_var.set("Colok / aktifkan adapter dengan gateway IPv4.")
        self.health_var.set("Health: —")
        self.metric_var.set("Metric: —")
        self.health_label.configure(text_color=self.colors["muted"])
        self.primary_btn.configure(state="disabled")

    def set_health(self, result: HealthResult | None, loading: bool = False) -> None:
        c = self.colors
        if loading:
            self.health_var.set("Health: mengecek…")
            self.health_label.configure(text_color=c["muted"])
            return
        if result is None:
            self.health_var.set("Health: —")
            self.health_label.configure(text_color=c["muted"])
            return
        lat = f"{result.latency_ms:.0f} ms" if result.latency_ms is not None else "—"
        jit = f"{result.jitter_ms:.0f} ms" if result.jitter_ms is not None else "—"
        self.health_var.set(
            f"Health: {result.status}  ·  latency {lat}  ·  jitter {jit}  ·  loss {result.loss_pct:.0f}%"
        )
        color = {"Baik": c["ok"], "Lemah": c["warn"], "Mati": c["bad"]}.get(result.status, c["muted"])
        self.health_label.configure(text_color=color)


class SettingsWindow(ctk.CTkToplevel):
    def __init__(self, master: "DarkbinaryApp") -> None:
        super().__init__(master)
        self.master_app = master
        self.title("Pengaturan — Darkbinary")
        self.geometry("520x520")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()

        colors = master.colors
        self.configure(fg_color=colors["bg"])

        ctk.CTkLabel(self, text="Pengaturan", font=ctk.CTkFont(size=22, weight="bold"), text_color=colors["text"]).pack(
            anchor="w", padx=20, pady=(18, 8)
        )

        form = ctk.CTkFrame(self, fg_color=colors["panel"], corner_radius=12)
        form.pack(fill="both", expand=True, padx=20, pady=(0, 12))

        ctk.CTkLabel(form, text="Tampilan", font=ctk.CTkFont(weight="bold"), text_color=colors["text"]).pack(
            anchor="w", padx=16, pady=(14, 4)
        )
        self.appearance = ctk.CTkSegmentedButton(
            form, values=["Gelap", "Terang"], command=self._on_appearance
        )
        self.appearance.set("Gelap" if master.settings.data.get("appearance") == "dark" else "Terang")
        self.appearance.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkLabel(form, text="Tema warna", font=ctk.CTkFont(weight="bold"), text_color=colors["text"]).pack(
            anchor="w", padx=16, pady=(4, 4)
        )
        labels = [THEME_LABELS[i] for i in THEME_IDS]
        self.theme_menu = ctk.CTkOptionMenu(form, values=labels, command=self._on_theme)
        cur = master.settings.data.get("theme") or DEFAULT_THEME
        self.theme_menu.set(THEME_LABELS.get(cur, THEME_LABELS[DEFAULT_THEME]))
        self.theme_menu.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkLabel(form, text="Monitor", font=ctk.CTkFont(weight="bold"), text_color=colors["text"]).pack(
            anchor="w", padx=16, pady=(8, 4)
        )
        self.potato = ctk.CTkCheckBox(form, text="Potato Mode (ping lebih jarang)", text_color=colors["text"])
        if master.settings.data.get("potato_mode"):
            self.potato.select()
        self.potato.pack(anchor="w", padx=16, pady=(0, 8))

        ctk.CTkLabel(form, text="Target ping (pisah koma)", text_color=colors["muted"]).pack(anchor="w", padx=16)
        self.ping_entry = ctk.CTkEntry(form)
        self.ping_entry.insert(0, ", ".join(master.settings.ping_targets()))
        self.ping_entry.pack(fill="x", padx=16, pady=(2, 10))

        ctk.CTkLabel(form, text="Update", font=ctk.CTkFont(weight="bold"), text_color=colors["text"]).pack(
            anchor="w", padx=16, pady=(8, 4)
        )
        self.check_upd = ctk.CTkCheckBox(form, text="Cek update saat start (bila ada release)", text_color=colors["text"])
        if master.settings.data.get("check_updates", True):
            self.check_upd.select()
        self.check_upd.pack(anchor="w", padx=16, pady=(0, 14))

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=20, pady=(0, 16))
        ctk.CTkButton(actions, text="Buka folder settings", fg_color=colors["panel2"], command=self._open_folder).pack(
            side="left"
        )
        ctk.CTkButton(actions, text="Simpan", fg_color=colors["teal"], hover_color=colors["teal_hover"], command=self._save).pack(
            side="right"
        )
        ctk.CTkButton(actions, text="Batal", fg_color=colors["border"], command=self.destroy).pack(side="right", padx=8)

    def _on_appearance(self, value: str) -> None:
        appearance = "dark" if value == "Gelap" else "light"
        self.master_app.apply_theme(appearance, self.master_app.settings.data.get("theme") or DEFAULT_THEME)

    def _on_theme(self, label: str) -> None:
        tid = next((k for k, v in THEME_LABELS.items() if v == label), DEFAULT_THEME)
        self.master_app.apply_theme(self.master_app.settings.data.get("appearance") or DEFAULT_APPEARANCE, tid)

    def _open_folder(self) -> None:
        path = app_dir()
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(path)  # type: ignore[attr-defined]

    def _save(self) -> None:
        appearance = "dark" if self.appearance.get() == "Gelap" else "light"
        label = self.theme_menu.get()
        tid = next((k for k, v in THEME_LABELS.items() if v == label), DEFAULT_THEME)
        raw = self.ping_entry.get().replace(";", ",")
        targets = [p.strip() for p in raw.split(",") if p.strip()]
        self.master_app.settings.update(
            appearance=appearance,
            theme=tid,
            potato_mode=bool(self.potato.get()),
            ping_targets=targets or ["1.1.1.1", "8.8.8.8"],
            check_updates=bool(self.check_upd.get()),
        )
        self.master_app.apply_theme(appearance, tid)
        self.master_app._log("Pengaturan disimpan")
        self.destroy()


class DarkbinaryApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.version = read_version() or __version__
        self.settings = SettingsStore()
        appearance = str(self.settings.data.get("appearance") or DEFAULT_APPEARANCE)
        theme = str(self.settings.data.get("theme") or DEFAULT_THEME)
        self.colors = resolve_theme(appearance, theme)
        ctk.set_appearance_mode(appearance)

        self.title(f"Darkbinary  v{self.version}")
        geo = str(self.settings.data.get("window_geometry") or "960x700")
        self.geometry(geo)
        self.minsize(860, 600)
        self.configure(fg_color=self.colors["bg"])

        self.admin = is_admin()
        self.adapters: list[AdapterInfo] = []
        self.snapshot: MetricSnapshot | None = None
        self.action_log: list[str] = []
        self._health_stop = threading.Event()
        self._busy = False

        self._build_menubar()
        self._build()
        self.after(120, self.refresh_adapters)
        self.after(500, self._start_health_loop)
        self.after(1500, self._maybe_check_updates_silent)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def apply_theme(self, appearance: str, theme: str) -> None:
        self.colors = resolve_theme(appearance, theme)
        ctk.set_appearance_mode(appearance)
        self.settings.data["appearance"] = appearance
        self.settings.data["theme"] = theme
        # Rebuild shell to apply colors consistently
        for child in self.winfo_children():
            child.destroy()
        self._build_menubar()
        self._build()
        self.refresh_adapters()

    def _build_menubar(self) -> None:
        menubar = tk.Menu(self)
        file_m = tk.Menu(menubar, tearoff=0)
        file_m.add_command(label="Refresh adapter", command=self.refresh_adapters)
        file_m.add_command(label="Pulihkan default Windows", command=self.revert)
        file_m.add_separator()
        file_m.add_command(label="Keluar", command=self._on_close)
        menubar.add_cascade(label="File", menu=file_m)

        view_m = tk.Menu(menubar, tearoff=0)
        view_m.add_command(label="Pengaturan…", command=self.open_settings)
        view_m.add_command(label="Buka folder settings…", command=self.open_settings_folder)
        menubar.add_cascade(label="Tampilan", menu=view_m)

        help_m = tk.Menu(menubar, tearoff=0)
        help_m.add_command(label="Cara pakai…", command=self.show_howto)
        help_m.add_command(label="Periksa pembaruan…", command=self.check_updates)
        help_m.add_separator()
        help_m.add_command(label="Tentang Darkbinary", command=self.show_about)
        menubar.add_cascade(label="Bantuan", menu=help_m)
        self.configure(menu=menubar)

    def _build(self) -> None:
        c = self.colors
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=18, pady=(16, 8))

        ctk.CTkLabel(
            header, text="Darkbinary", font=ctk.CTkFont(size=26, weight="bold"), text_color=c["text"]
        ).pack(side="left")
        ctk.CTkLabel(header, text="Darkbinary · galaxy twin", text_color=c["muted"]).pack(side="left", padx=12)

        admin_text = "Admin: ya" if self.admin else "Admin: tidak — ubah route butuh Administrator"
        self.admin_label = ctk.CTkLabel(
            header, text=admin_text, text_color=(c["ok"] if self.admin else c["warn"])
        )
        self.admin_label.pack(side="right")

        mode = ctk.CTkFrame(self, fg_color=c["panel"], corner_radius=12)
        mode.pack(fill="x", padx=18, pady=(0, 10))
        ctk.CTkLabel(mode, text="Mode:", font=ctk.CTkFont(weight="bold"), text_color=c["text"]).pack(
            side="left", padx=(12, 8), pady=10
        )
        self.mode = ctk.CTkSegmentedButton(
            mode,
            values=["Manual", "Otomatis (fase berikutnya)", "Per-app (fase berikutnya)"],
            command=self._on_mode_change,
        )
        self.mode.set("Manual")
        self.mode.pack(side="left", padx=(0, 12), pady=10)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self.card_a = AdapterCard(body, c, on_set_primary=self.set_primary, on_rename=self.rename_adapter)
        self.card_b = AdapterCard(body, c, on_set_primary=self.set_primary, on_rename=self.rename_adapter)
        self.card_a.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.card_b.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.card_a.clear()
        self.card_b.clear()

        controls = ctk.CTkFrame(self, fg_color=c["panel"], corner_radius=12)
        controls.pack(fill="x", padx=18, pady=(0, 8))
        ctk.CTkButton(
            controls, text="Refresh", width=120, fg_color=c["teal"], hover_color=c["teal_hover"], command=self.refresh_adapters
        ).pack(side="left", padx=12, pady=10)
        ctk.CTkButton(
            controls, text="Pulihkan default", width=150, fg_color=c["border"], command=self.revert
        ).pack(side="left", padx=4, pady=10)
        ctk.CTkButton(
            controls, text="Pengaturan", width=120, fg_color=c["panel2"], command=self.open_settings
        ).pack(side="left", padx=8, pady=10)
        ctk.CTkButton(
            controls, text="Cek update", width=110, fg_color=c["teal_deep"], hover_color=c["teal_hover"], command=self.check_updates
        ).pack(side="right", padx=12, pady=10)

        self.status_var = ctk.StringVar(value="Siap.")
        ctk.CTkLabel(self, textvariable=self.status_var, anchor="w", text_color=c["muted"]).pack(
            fill="x", padx=22, pady=(0, 4)
        )

        self.log_box = ctk.CTkTextbox(
            self, height=120, fg_color=c["panel"], text_color=c["text"], border_color=c["border"], border_width=1
        )
        self.log_box.pack(fill="x", padx=18, pady=(0, 16))
        self.log_box.insert("end", "Log aksi akan muncul di sini.\n")
        self.log_box.configure(state="disabled")

    def _on_mode_change(self, value: str) -> None:
        if value != "Manual":
            self.mode.set("Manual")
            messagebox.showinfo(
                "Belum tersedia",
                "Mode Otomatis dan Per-app dijadwalkan di fase berikutnya.\nMVP sekarang: Manual + monitor.",
            )

    def open_settings(self) -> None:
        SettingsWindow(self)

    def open_settings_folder(self) -> None:
        path = app_dir()
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(path)  # type: ignore[attr-defined]

    def show_howto(self) -> None:
        win = ctk.CTkToplevel(self)
        win.title("Cara pakai — Darkbinary")
        win.geometry("560x520")
        win.transient(self)
        box = ctk.CTkTextbox(win)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        box.insert("end", HOW_TO_TEXT)
        box.configure(state="disabled")

    def show_about(self) -> None:
        repo = str(self.settings.data.get("github_repo") or DEFAULT_REPO)
        messagebox.showinfo(
            "Tentang Darkbinary",
            ABOUT_TEXT.format(version=self.version, repo=repo),
        )

    def _log(self, line: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        text = f"[{stamp}] {line}"
        self.action_log.append(text)
        self.log_box.configure(state="normal")
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _set_status(self, text: str) -> None:
        self.status_var.set(text)

    def refresh_adapters(self) -> None:
        if self._busy:
            return
        self._busy = True
        self._set_status("Memuat adapter…")

        def work() -> None:
            err: str | None = None
            adapters: list[AdapterInfo] = []
            try:
                adapters = discover_adapters()
            except Exception as exc:  # noqa: BLE001
                err = str(exc)
            self.after(0, lambda: self._on_adapters_loaded(adapters, err))

        threading.Thread(target=work, daemon=True).start()

    def _on_adapters_loaded(self, adapters: list[AdapterInfo], err: str | None) -> None:
        self._busy = False
        if err:
            self._set_status(f"Gagal deteksi adapter: {err}")
            self._log(f"ERROR discover: {err}")
            return

        self.adapters = adapters
        if self.snapshot is None and adapters:
            try:
                self.snapshot = capture_metrics([a.interface_index for a in adapters])
                self._log(
                    f"Snapshot metric ({self.snapshot.captured_at}): "
                    + ", ".join(f"{i}={m}" for i, m in self.snapshot.metrics.items())
                )
            except Exception as exc:  # noqa: BLE001
                self._log(f"Peringatan: gagal snapshot metric ({exc})")

        hints = self.settings.data.get("preferred_hints") or {}
        for card in (self.card_a, self.card_b):
            card.clear()

        for i, adapter in enumerate(adapters[:2]):
            label = self.settings.get_label(adapter.key, adapter.suggested_label(hints))
            (self.card_a, self.card_b)[i].bind_adapter(adapter, label)

        count = len(adapters)
        if count == 0:
            self._set_status("Tidak ada adapter Up dengan gateway IPv4.")
        elif count == 1:
            self._set_status("1 adapter terdeteksi. Mode Manual tetap bisa dipakai.")
        else:
            self._set_status(f"{count} adapter terdeteksi. Menampilkan 2 pertama.")
        self._log(f"Refresh: {count} adapter")

    def rename_adapter(self, adapter: AdapterInfo, label: str) -> None:
        clean = label.strip() or adapter.suggested_label(self.settings.data.get("preferred_hints") or {})
        self.settings.set_label(adapter.key, clean)
        self._log(f"Label disimpan: {adapter.alias} → {clean}")
        self._set_status(f"Label '{clean}' tersimpan.")

    def set_primary(self, adapter: AdapterInfo) -> None:
        if not self.admin:
            messagebox.showwarning(
                "Butuh Administrator",
                "Fitur ini butuh Run as Administrator.\n\n"
                "Pakai 'Buka Darkbinary (Admin).bat' atau klik kanan exe → Run as administrator.",
            )
            return
        if self._busy:
            return

        label = self.settings.get_label(
            adapter.key, adapter.suggested_label(self.settings.data.get("preferred_hints") or {})
        )
        ok = messagebox.askyesno(
            "Konfirmasi",
            f"Jadikan '{label}' sebagai jalur utama?\n\n"
            f"Adapter: {adapter.alias}\nIP: {adapter.ipv4}\n\n"
            "Metric adapter ini akan diprioritaskan (angka kecil menang).",
        )
        if not ok:
            return

        self._busy = True
        self._set_status(f"Mengatur utama: {label}…")
        others = [a.interface_index for a in self.adapters if a.interface_index != adapter.interface_index]

        def work() -> None:
            err: str | None = None
            logs: list[str] = []
            try:
                logs = apply_primary(adapter.interface_index, others)
            except Exception as exc:  # noqa: BLE001
                err = str(exc)
            self.after(0, lambda: self._on_primary_done(label, logs, err))

        threading.Thread(target=work, daemon=True).start()

    def _on_primary_done(self, label: str, logs: list[str], err: str | None) -> None:
        self._busy = False
        for line in logs:
            self._log(line)
        if err:
            messagebox.showerror("Gagal", f"Gagal mengubah metric:\n{err}")
            self._set_status("Gagal mengubah jalur utama.")
            self._log(f"ERROR apply_primary: {err}")
            return
        self._set_status(f"Utama sekarang: {label}")
        self.refresh_adapters()

    def revert(self) -> None:
        if not self.admin:
            messagebox.showwarning("Butuh Administrator", "Pulihkan default butuh Run as Administrator.")
            return
        if not self.snapshot or not self.snapshot.metrics:
            messagebox.showinfo("Tidak ada snapshot", "Belum ada snapshot metric dari saat app start.")
            return
        if self._busy:
            return
        if not messagebox.askyesno("Pulihkan default", "Kembalikan InterfaceMetric seperti snapshot saat start?"):
            return

        self._busy = True
        self._set_status("Memulihkan metric…")
        snap = self.snapshot

        def work() -> None:
            err: str | None = None
            logs: list[str] = []
            try:
                logs = restore_metrics(snap)
            except Exception as exc:  # noqa: BLE001
                err = str(exc)
            self.after(0, lambda: self._on_revert_done(logs, err))

        threading.Thread(target=work, daemon=True).start()

    def _on_revert_done(self, logs: list[str], err: str | None) -> None:
        self._busy = False
        for line in logs:
            self._log(line)
        if err:
            messagebox.showerror("Gagal", f"Gagal pulihkan:\n{err}")
            self._set_status("Gagal pulihkan default.")
            return
        self._set_status("Metric dipulihkan ke snapshot awal.")
        self.refresh_adapters()

    def check_updates(self) -> None:
        self._set_status("Mengecek update…")
        threading.Thread(target=self._check_updates_worker, daemon=True).start()

    def _check_updates_worker(self) -> None:
        repo = str(self.settings.data.get("github_repo") or DEFAULT_REPO)
        try:
            data = fetch_latest(repo)
            tag, html, setup_url, zip_url = pick_assets(data)
            self.after(0, self._check_updates_done, tag, html, None, setup_url, zip_url)
        except urllib.error.HTTPError as e:
            err = "NO_RELEASE" if e.code == 404 else f"HTTP {e.code}"
            self.after(0, self._check_updates_done, None, f"https://github.com/{repo}/releases", err, "", "")
        except Exception as e:  # noqa: BLE001
            self.after(
                0,
                self._check_updates_done,
                None,
                f"https://github.com/{repo}/releases",
                str(e),
                "",
                "",
            )

    def _check_updates_done(
        self,
        remote: Optional[str],
        url: str,
        error: Optional[str],
        setup_url: str = "",
        zip_url: str = "",
    ) -> None:
        if error and remote is None:
            self._set_status("Cek update selesai")
            if error == "NO_RELEASE":
                messagebox.showinfo(
                    "Update",
                    f"Belum ada release publik.\nVersi lokal: {self.version}\n\n"
                    "Setelah release pertama, unduhan in-app akan aktif.",
                )
            else:
                messagebox.showwarning("Update", f"Gagal cek update: {error}")
                if messagebox.askyesno("Update", "Buka halaman Releases?"):
                    webbrowser.open(url)
            return

        self._set_status("Cek update selesai")
        remote = remote or ""
        if remote and version_tuple(remote) > version_tuple(self.version):
            if messagebox.askyesno(
                "Update",
                f"Ada versi baru!\n\nLokal: {self.version}\nTerbaru: {remote}\n\nUnduh sekarang?",
            ):
                asset = setup_url or zip_url
                if not asset:
                    messagebox.showinfo("Update", "Tidak ada file Setup/Portable di release.")
                    webbrowser.open(url)
                    return
                threading.Thread(
                    target=self._download_update_worker,
                    args=(asset, bool(setup_url), remote),
                    daemon=True,
                ).start()
            elif messagebox.askyesno("Update", "Buka halaman release saja?"):
                webbrowser.open(url)
        else:
            messagebox.showinfo(
                "Update",
                f"Darkbinary sudah yang terbaru.\nLokal: {self.version}"
                + (f"\nRemote: {remote}" if remote else ""),
            )

    def _download_update_worker(self, url: str, is_setup: bool, remote: str) -> None:
        try:
            def prog(pct: int) -> None:
                self.after(0, lambda: self._set_status(f"Mengunduh update… {pct}%"))

            dest = download_asset(url, remote=remote, progress=prog)
            self.after(0, self._download_update_done, dest, is_setup, None)
        except Exception as e:  # noqa: BLE001
            self.after(0, self._download_update_done, None, is_setup, str(e))

    def _download_update_done(self, path: Optional[Path], is_setup: bool, error: Optional[str]) -> None:
        if error or path is None:
            self._set_status("Unduhan gagal")
            messagebox.showerror("Update", f"Gagal unduh: {error or 'unknown'}")
            return
        self._set_status(f"Update siap: {path.name}")
        if is_setup or path.suffix.lower() == ".exe":
            if messagebox.askyesno("Update", f"Jalankan installer / exe update?\n{path}\n\nApp akan tetap terbuka sampai kamu tutup."):
                subprocess.Popen([str(path)], shell=True)
        else:
            messagebox.showinfo(
                "Update",
                f"Portable ZIP di:\n{path}\n\nExtract lalu ganti folder app lama.",
            )
            webbrowser.open(path.parent.as_uri())

    def _maybe_check_updates_silent(self) -> None:
        if not self.settings.data.get("check_updates", True):
            return
        # Silent: only notify if newer exists; ignore 404 quietly
        def work() -> None:
            repo = str(self.settings.data.get("github_repo") or DEFAULT_REPO)
            try:
                data = fetch_latest(repo)
                tag, html, setup_url, zip_url = pick_assets(data)
                if tag and version_tuple(tag) > version_tuple(self.version):
                    self.after(
                        0,
                        lambda: self._set_status(f"Update tersedia: v{tag} — Bantuan → Periksa pembaruan"),
                    )
            except Exception:
                return

        threading.Thread(target=work, daemon=True).start()

    def _start_health_loop(self) -> None:
        def loop() -> None:
            while not self._health_stop.is_set():
                adapters = list(self.adapters)
                targets = self.settings.ping_targets()
                results: dict[int, HealthResult] = {}
                if adapters:
                    self.after(0, lambda: self._mark_health_loading(adapters))
                    for adapter in adapters[:2]:
                        if self._health_stop.is_set():
                            break
                        try:
                            results[adapter.interface_index] = check_adapter_health(adapter.ipv4, targets)
                        except Exception as exc:  # noqa: BLE001
                            results[adapter.interface_index] = HealthResult(None, None, 100.0, "Mati", str(exc))
                    self.after(0, lambda r=results: self._apply_health(r))
                self._health_stop.wait(self.settings.health_interval())

        threading.Thread(target=loop, daemon=True).start()

    def _mark_health_loading(self, adapters: list[AdapterInfo]) -> None:
        mapping = {a.interface_index: a for a in adapters}
        for card in (self.card_a, self.card_b):
            if card.adapter and card.adapter.interface_index in mapping:
                card.set_health(None, loading=True)

    def _apply_health(self, results: dict[int, HealthResult]) -> None:
        for card in (self.card_a, self.card_b):
            if card.adapter and card.adapter.interface_index in results:
                card.set_health(results[card.adapter.interface_index])

    def _on_close(self) -> None:
        try:
            self.settings.update(window_geometry=self.geometry())
        except Exception:
            pass
        self._health_stop.set()
        self.destroy()
