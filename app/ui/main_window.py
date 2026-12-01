from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.error
import uuid
import webbrowser
from collections import deque
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Callable, Optional

import customtkinter as ctk
from PIL import Image

from app import __version__, read_version
from app.export_log import export_action_log, export_health_report
from app.i18n import t
from app.net.adapters import AdapterInfo, discover_adapters
from app.net.audit import list_established
from app.net.failover import FailoverEngine
from app.net.health import HealthResult, check_many
from app.net.health_history import HistorySample, append_sample, load_samples, prune_old, summarize
from app.net.isp_detect import probe_adapter_isp
from app.net.privilege import is_admin, relaunch_as_admin
from app.net.routes import MetricSnapshot, apply_primary, capture_metrics, restore_metrics
from app.net.score import link_score, score_label
from app.net.speedcheck import quick_download_mbps
from app.profiles import PROFILES, profile_by_id
from app.providers import assign_router_labels, ensure_provider_badges
from app.shortcuts import ensure_start_menu_shortcut, is_start_menu_installed, remove_start_menu_shortcut
from app.startup import is_startup_enabled, set_startup
from app.storage.settings import SettingsStore, app_dir
from app.themes import (
    DEFAULT_APPEARANCE,
    DEFAULT_THEME,
    THEME_IDS,
    THEME_LABELS,
    ThemeColors,
    resolve_theme,
)
from app.ui.sparkline import Sparkline
from app.updater import (
    DEFAULT_REPO,
    classify_bump,
    download_asset,
    fetch_latest,
    pick_assets,
    version_tuple,
)


def _assets_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "assets"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parents[2] / "assets"


class AdapterCard(ctk.CTkFrame):
    def __init__(
        self,
        master,
        colors: ThemeColors,
        lang: str,
        on_set_primary: Callable[[AdapterInfo], None],
        on_rename: Callable[[AdapterInfo, str], None],
        on_custom_logo: Callable[[AdapterInfo], None],
        **kwargs,
    ) -> None:
        super().__init__(
            master,
            corner_radius=14,
            fg_color=colors["panel"],
            border_width=1,
            border_color=colors["border"],
            **kwargs,
        )
        self.colors = colors
        self.lang = lang
        self.adapter: AdapterInfo | None = None
        self.on_set_primary = on_set_primary
        self.on_rename = on_rename
        self.on_custom_logo = on_custom_logo
        self._last_health: HealthResult | None = None
        self._badge_img: ctk.CTkImage | None = None
        self.public_ip = ""
        self.provider_name = ""
        self.provider_id = "unknown"
        self.provider_asn = ""
        self.provider_org = ""
        self.score = 0.0
        self.last_mbps: float | None = None
        self._latency_hist: deque[float] = deque(maxlen=40)

        self.label_var = ctk.StringVar(value="—")
        self.meta_var = ctk.StringVar(value=t("adapter_empty_hint", lang))
        self.provider_var = ctk.StringVar(value="")
        self.asn_var = ctk.StringVar(value="")
        self.org_var = ctk.StringVar(value="")
        self.health_var = ctk.StringVar(value=t("health_idle", lang))
        self.score_var = ctk.StringVar(value="Score: —")
        self.metric_var = ctk.StringVar(value=t("metric", lang, value="—"))
        self.ip_var = ctk.StringVar(value="Public IP: —")

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(14, 6))

        self.badge = ctk.CTkLabel(top, text="", width=52, height=52)
        self.badge.pack(side="left", padx=(0, 10))

        mid = ctk.CTkFrame(top, fg_color="transparent")
        mid.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.title = ctk.CTkEntry(
            mid,
            textvariable=self.label_var,
            font=ctk.CTkFont(size=17, weight="bold"),
            fg_color=colors["panel2"],
            border_color=colors["border"],
            text_color=colors["text"],
        )
        self.title.pack(fill="x", pady=(0, 4))
        self.provider_lbl = ctk.CTkLabel(
            mid, textvariable=self.provider_var, anchor="w", text_color=colors["teal"]
        )
        self.provider_lbl.pack(fill="x")
        self.asn_lbl = ctk.CTkLabel(
            mid, textvariable=self.asn_var, anchor="w", text_color=colors["muted"],
            font=ctk.CTkFont(size=12),
        )
        self.asn_lbl.pack(fill="x")
        self.org_lbl = ctk.CTkLabel(
            mid, textvariable=self.org_var, anchor="w", text_color=colors["muted"],
            font=ctk.CTkFont(size=12),
        )
        self.org_lbl.pack(fill="x")

        side = ctk.CTkFrame(top, fg_color="transparent")
        side.pack(side="right")
        self.save_btn = ctk.CTkButton(
            side, text=t("save_label", lang), width=100, fg_color=colors["teal"], hover_color=colors["teal_hover"], command=self._save_label
        )
        self.save_btn.pack(pady=(0, 4))
        self.custom_btn = ctk.CTkButton(
            side, text="Logo kustom", width=100, fg_color=colors["panel2"], command=self._custom_logo
        )
        self.custom_btn.pack()

        self.meta_lbl = ctk.CTkLabel(self, textvariable=self.meta_var, justify="left", anchor="w", text_color=colors["muted"])
        self.meta_lbl.pack(fill="x", padx=14, pady=(0, 2))
        self.ip_lbl = ctk.CTkLabel(self, textvariable=self.ip_var, justify="left", anchor="w", text_color=colors["muted"])
        self.ip_lbl.pack(fill="x", padx=14, pady=(0, 2))
        self.health_label = ctk.CTkLabel(
            self, textvariable=self.health_var, justify="left", anchor="w",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=colors["muted"],
        )
        self.health_label.pack(fill="x", padx=14, pady=(0, 2))
        self.score_lbl = ctk.CTkLabel(self, textvariable=self.score_var, justify="left", anchor="w", text_color=colors["text"])
        self.score_lbl.pack(fill="x", padx=14, pady=(0, 2))
        self.metric_lbl = ctk.CTkLabel(self, textvariable=self.metric_var, justify="left", anchor="w", text_color=colors["muted"])
        self.metric_lbl.pack(fill="x", padx=14, pady=(0, 4))

        self.spark = Sparkline(
            self,
            width=320,
            height=78,
            color=colors["teal"],
            bg=colors["panel2"],
            title="Latency",
            unit="ms",
        )
        self.spark.pack(fill="x", padx=14, pady=(0, 8))


        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=14, pady=(0, 14))
        self.primary_btn = ctk.CTkButton(
            actions, text=t("use_primary", lang), fg_color=colors["teal_deep"], hover_color=colors["teal_hover"], command=self._set_primary
        )
        self.primary_btn.pack(side="left")

    def _save_label(self) -> None:
        if self.adapter:
            self.on_rename(self.adapter, self.label_var.get())

    def _set_primary(self) -> None:
        if self.adapter:
            self.on_set_primary(self.adapter)

    def _custom_logo(self) -> None:
        if self.adapter:
            self.on_custom_logo(self.adapter)

    def set_badge_from_path(self, path: Path | None, provider_id: str = "unknown") -> None:
        badge_dir = _assets_dir() / "providers"
        ensure_provider_badges(badge_dir)
        use = path if path and path.is_file() else badge_dir / f"{provider_id}.png"
        if not use.exists():
            use = badge_dir / "unknown.png"
        try:
            img = Image.open(use)
            self._badge_img = ctk.CTkImage(light_image=img, dark_image=img, size=(52, 52))
            self.badge.configure(image=self._badge_img, text="")
        except OSError:
            self.badge.configure(image=None, text="•")

    def bind_adapter(self, adapter: AdapterInfo, label: str) -> None:
        self.adapter = adapter
        self.label_var.set(label)
        media = t("media_lan", self.lang) if adapter.media == "ethernet" else (
            t("media_wifi", self.lang) if adapter.media == "wifi" else adapter.media
        )
        mac = adapter.mac[-8:] if adapter.mac else "—"
        self.meta_var.set(
            f"{media} · {adapter.alias}\n{adapter.description}\n"
            f"IP {adapter.ipv4}  ·  GW {adapter.gateway}  ·  MAC …{mac}"
        )
        self.metric_var.set(t("metric", self.lang, value=adapter.metric if adapter.metric is not None else "—"))
        self.primary_btn.configure(state="normal")

    def clear(self) -> None:
        self.adapter = None
        self._last_health = None
        self.public_ip = ""
        self.provider_name = ""
        self.provider_id = "unknown"
        self.provider_asn = ""
        self.provider_org = ""
        self.score = 0.0
        self.last_mbps = None
        self.label_var.set(t("adapter_empty", self.lang))
        self.provider_var.set("")
        self.asn_var.set("")
        self.org_var.set("")
        self.meta_var.set(t("adapter_empty_hint", self.lang))
        self.health_var.set(t("health_idle", self.lang))
        self.score_var.set("Score: —")
        self.ip_var.set("Public IP: —")
        self.metric_var.set(t("metric", self.lang, value="—"))
        self.health_label.configure(text_color=self.colors["muted"])
        self.primary_btn.configure(state="disabled")
        self.badge.configure(image=None, text="")
        self.spark._values.clear()
        self.spark.redraw()

    def apply_isp(
        self,
        provider_id: str,
        provider_name: str,
        public_ip: str,
        custom_logo: Path | None,
        *,
        as_text: str = "",
        org: str = "",
    ) -> None:
        self.provider_id = provider_id
        self.provider_name = provider_name
        self.provider_asn = as_text
        self.provider_org = org
        self.public_ip = public_ip
        self.provider_var.set(f"Provider: {provider_name}" if provider_name else "Provider: mendeteksi…")
        self.asn_var.set(f"ASN: {as_text}" if as_text else "ASN: —")
        # Jangan ulang nama pendek di baris Org
        org_show = org.strip()
        if org_show and provider_name and org_show.lower() == provider_name.lower():
            org_show = ""
        self.org_var.set(f"Org: {org_show}" if org_show else "Org: —")
        self.ip_var.set(f"Public IP: {public_ip or '—'}")
        self.set_badge_from_path(custom_logo, provider_id)

    def set_health(self, result: HealthResult | None, loading: bool = False) -> None:
        c = self.colors
        if loading:
            if self._last_health is None:
                self.health_var.set(t("health_checking", self.lang))
            return
        if result is None:
            self.health_var.set(t("health_idle", self.lang))
            return
        self._last_health = result
        self.score = link_score(result, mbps=self.last_mbps)
        lat = f"{result.latency_ms:.0f} ms" if result.latency_ms is not None else "—"
        jit = f"{result.jitter_ms:.0f} ms" if result.jitter_ms is not None else "—"
        speed = f"  ·  ~{self.last_mbps:.1f} Mbps" if self.last_mbps is not None else ""
        self.health_var.set(f"Health: {result.status}  ·  {lat}  ·  jitter {jit}  ·  loss {result.loss_pct:.0f}%{speed}")
        self.score_var.set(f"Score: {self.score:.0f} ({score_label(self.score, self.lang)})")
        color = {"Baik": c["ok"], "Lemah": c["warn"], "Mati": c["bad"]}.get(result.status, c["muted"])
        self.health_label.configure(text_color=color)
        if result.latency_ms is not None:
            self.spark.set_bg(c["panel2"])
            self.spark.push(result.latency_ms)



class DarkbinaryApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.version = read_version() or __version__
        self.settings = SettingsStore()
        self.lang = self.settings.lang()
        appearance = str(self.settings.data.get("appearance") or DEFAULT_APPEARANCE)
        theme = str(self.settings.data.get("theme") or DEFAULT_THEME)
        self.colors = resolve_theme(appearance, theme)
        ctk.set_appearance_mode(appearance)
        ensure_provider_badges(_assets_dir() / "providers")

        self.title(f"Darkbinary  v{self.version}")
        self.geometry(str(self.settings.data.get("window_geometry") or "1100x780"))
        self.minsize(960, 680)
        self.configure(fg_color=self.colors["bg"])
        self._set_window_icon()
        self.after(250, self._set_window_icon)

        self.admin = is_admin()
        self.adapters: list[AdapterInfo] = []
        self.snapshot: MetricSnapshot | None = None
        self.action_log: list[str] = []
        self._health_stop = threading.Event()
        self._busy = False
        self._health_running = False
        self._overlay: ctk.CTkFrame | None = None
        self._failover = FailoverEngine()
        self._auto_mode = bool(self.settings.data.get("auto_mode"))
        self._tray_icon = None
        self._closing = False
        self._last_speed_at = 0.0
        self._speed_running = False
        self._history_prune_at = 0.0
        self._known_adapter_keys: set[str] = set()
        self._update_available: str = ""

        self._build_menubar()
        self._build()
        self.bind("<Escape>", lambda _e: self.close_overlay())
        self.after(100, self.refresh_adapters)
        self.after(400, self._start_health_loop)
        self.after(800, self._ensure_start_menu)
        self.after(1600, self._maybe_check_updates_silent)
        self.after(2000, self._setup_tray)
        self.protocol("WM_DELETE_WINDOW", self._on_close_request)

    def _set_window_icon(self) -> None:
        assets = _assets_dir()
        ico = assets / "app_icon.ico"
        png = assets / "app_icon.png"
        try:
            if ico.exists():
                self.iconbitmap(default=str(ico))
                self.wm_iconbitmap(str(ico))
        except Exception:
            pass
        # iconphoto = yang Windows sering pakai di taskbar saat dijalankan via python.exe
        try:
            from PIL import ImageTk

            src = png if png.exists() else ico
            if not src.exists():
                return
            img = Image.open(src).convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
            self._tk_icon = ImageTk.PhotoImage(img)
            self.iconphoto(True, self._tk_icon)
            try:
                self.wm_iconphoto(True, self._tk_icon)
            except Exception:
                pass
        except Exception:
            pass

    def _build_menubar(self) -> None:
        lang = self.lang
        menubar = tk.Menu(self)
        file_m = tk.Menu(menubar, tearoff=0)
        file_m.add_command(label=t("menu_refresh", lang), command=self.refresh_adapters)
        file_m.add_command(label=t("menu_revert", lang), command=self.revert)
        file_m.add_command(label="Export log…", command=self.export_logs)
        file_m.add_command(label="Export health CSV…", command=self.export_health)
        file_m.add_separator()
        file_m.add_command(label=t("menu_exit", lang), command=self._force_quit)
        menubar.add_cascade(label=t("menu_file", lang), menu=file_m)

        tools_m = tk.Menu(menubar, tearoff=0)
        tools_m.add_command(label="Audit koneksi…", command=self.show_audit)
        tools_m.add_command(label="Launcher per-app…", command=self.show_launcher)
        tools_m.add_command(label="Riwayat health…", command=self.show_health_history)
        tools_m.add_command(label="Cek kecepatan sekarang", command=self.run_speed_check_now)
        menubar.add_cascade(label="Alat", menu=tools_m)

        view_m = tk.Menu(menubar, tearoff=0)
        view_m.add_command(label=t("menu_settings", lang), command=self.open_settings)
        view_m.add_command(label=t("menu_settings_folder", lang), command=self.open_settings_folder)
        menubar.add_cascade(label=t("menu_view", lang), menu=view_m)

        help_m = tk.Menu(menubar, tearoff=0)
        help_m.add_command(label=t("menu_howto", lang), command=self.show_howto)
        help_m.add_command(label=t("menu_updates", lang), command=self.check_updates)
        help_m.add_separator()
        help_m.add_command(label=t("menu_about", lang), command=self.show_about)
        menubar.add_cascade(label=t("menu_help", lang), menu=help_m)
        self.configure(menu=menubar)

    def _build(self) -> None:
        c = self.colors
        lang = self.lang

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=18, pady=(14, 6))
        brand = ctk.CTkFrame(header, fg_color="transparent")
        brand.pack(side="left")
        icon_path = _assets_dir() / "app_icon.png"
        if icon_path.exists():
            try:
                img = Image.open(icon_path)
                self._brand_img = ctk.CTkImage(light_image=img, dark_image=img, size=(34, 34))
                ctk.CTkLabel(brand, image=self._brand_img, text="").pack(side="left", padx=(0, 10))
            except OSError:
                pass
        ctk.CTkLabel(brand, text="Darkbinary", font=ctk.CTkFont(size=26, weight="bold"), text_color=c["text"]).pack(side="left")

        # Admin chip — klik untuk relaunch elevated (UAC pakai icon Darkbinary.exe)
        if self.admin:
            chip_bg, chip_fg = c["teal_soft"], c["ok"]
            chip_text = t("admin_on", lang)
        else:
            chip_bg, chip_fg = "#3F1D0F", "#FDBA74"
            if str(self.settings.data.get("appearance")) == "light":
                chip_bg, chip_fg = "#FFEDD5", "#9A3412"
            chip_text = "Klik: buka sebagai Admin"
        self.admin_chip = ctk.CTkButton(
            header,
            text=chip_text,
            fg_color=chip_bg,
            hover_color=chip_bg,
            text_color=chip_fg,
            font=ctk.CTkFont(size=12, weight="bold"),
            corner_radius=999,
            width=220,
            command=self._on_admin_chip,
        )
        self.admin_chip.pack(side="right")

        # Profiles
        prof = ctk.CTkFrame(self, fg_color=c["panel"], corner_radius=12)
        prof.pack(fill="x", padx=18, pady=(0, 8))
        ctk.CTkLabel(prof, text="Profil:", font=ctk.CTkFont(weight="bold"), text_color=c["text"]).pack(
            side="left", padx=(12, 8), pady=10
        )
        for p in PROFILES:
            label = p.label_id if lang == "id" else p.label_en
            ctk.CTkButton(
                prof, text=label, width=120, fg_color=c["panel2"],
                command=lambda pid=p.id: self.apply_profile(pid),
            ).pack(side="left", padx=4, pady=10)

        mode = ctk.CTkFrame(self, fg_color=c["panel"], corner_radius=12)
        mode.pack(fill="x", padx=18, pady=(0, 8))
        ctk.CTkLabel(mode, text=t("mode", lang), font=ctk.CTkFont(weight="bold"), text_color=c["text"]).pack(
            side="left", padx=(12, 8), pady=10
        )
        self.mode = ctk.CTkSegmentedButton(
            mode,
            values=[t("mode_manual", lang), t("mode_auto", lang), t("mode_perapp", lang)],
            command=self._on_mode_change,
        )
        ui_mode = str(self.settings.data.get("ui_mode") or ("auto" if self._auto_mode else "manual"))
        if ui_mode == "perapp":
            self.mode.set(t("mode_perapp", lang))
        elif ui_mode == "auto" or self._auto_mode:
            self.mode.set(t("mode_auto", lang))
        else:
            self.mode.set(t("mode_manual", lang))
        self.mode.pack(side="left", padx=(0, 12), pady=10)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self.card_a = AdapterCard(body, c, lang, self.set_primary, self.rename_adapter, self.pick_custom_logo)
        self.card_b = AdapterCard(body, c, lang, self.set_primary, self.rename_adapter, self.pick_custom_logo)
        self.card_a.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.card_b.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.card_a.clear()
        self.card_b.clear()

        controls = ctk.CTkFrame(self, fg_color=c["panel"], corner_radius=12)
        controls.pack(fill="x", padx=18, pady=(0, 8))
        ctk.CTkButton(controls, text=t("refresh", lang), width=110, fg_color=c["teal"], hover_color=c["teal_hover"], command=self.refresh_adapters).pack(side="left", padx=10, pady=10)
        ctk.CTkButton(controls, text=t("revert", lang), width=140, fg_color=c["border"], command=self.revert).pack(side="left", padx=4, pady=10)
        ctk.CTkButton(controls, text=t("settings", lang), width=110, fg_color=c["panel2"], command=self.open_settings).pack(side="left", padx=6, pady=10)
        ctk.CTkButton(controls, text="Audit", width=90, fg_color=c["panel2"], command=self.show_audit).pack(side="left", padx=4, pady=10)
        ctk.CTkButton(controls, text=t("check_update", lang), width=110, fg_color=c["teal_deep"], hover_color=c["teal_hover"], command=self.check_updates).pack(side="right", padx=10, pady=10)

        self.status_var = ctk.StringVar(value=t("ready", lang))
        ctk.CTkLabel(self, textvariable=self.status_var, anchor="w", text_color=c["muted"]).pack(fill="x", padx=22, pady=(0, 4))
        self.log_box = ctk.CTkTextbox(self, height=100, fg_color=c["panel"], text_color=c["text"], border_color=c["border"], border_width=1)
        self.log_box.pack(fill="x", padx=18, pady=(0, 14))
        self.log_box.insert("end", "Log\n")
        self.log_box.configure(state="disabled")

    # --- Overlay ---
    def close_overlay(self) -> None:
        if self._overlay is not None:
            try:
                self._overlay.destroy()
            except Exception:
                pass
        self._overlay = None

    def _open_overlay(self, title: str, build_body: Callable[[ctk.CTkFrame], None], *, width: int = 560, height: int = 560, on_done: Callable[[], None] | None = None) -> None:
        self.close_overlay()
        c = self.colors
        dim = "#020617" if self.settings.data.get("appearance") == "dark" else "#94A3B8"
        overlay = ctk.CTkFrame(self, fg_color=dim, corner_radius=0)
        overlay.bind("<Button-1>", lambda _e: self.close_overlay())
        overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        overlay.lift()
        h = min(height, max(420, self.winfo_height() - 70))
        card = ctk.CTkFrame(overlay, fg_color=c["panel"], corner_radius=18, border_width=1, border_color=c["border"], width=width, height=h)
        card.place(relx=0.5, rely=0.5, anchor="center")
        card.pack_propagate(False)
        card.bind("<Button-1>", lambda _e: "break")
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(14, 8))
        ctk.CTkLabel(head, text=title, font=ctk.CTkFont(size=18, weight="bold"), text_color=c["text"]).pack(side="left")
        ctk.CTkButton(
            head, text=t("settings_done", self.lang), width=88, height=30, fg_color=c["teal"], hover_color=c["teal_hover"],
            command=on_done or self.close_overlay,
        ).pack(side="right")
        body = ctk.CTkScrollableFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        build_body(body)
        self._overlay = overlay

    def open_settings(self) -> None:
        lang = self.lang
        c = self.colors
        state: dict = {}

        def build(host: ctk.CTkFrame) -> None:
            ctk.CTkLabel(host, text=t("language", lang), font=ctk.CTkFont(weight="bold"), text_color=c["text"]).pack(anchor="w", padx=8, pady=(8, 4))
            language = ctk.CTkSegmentedButton(host, values=[t("lang_id", lang), t("lang_en", lang)])
            language.set(t("lang_id", lang) if lang == "id" else t("lang_en", lang))
            language.pack(fill="x", padx=8, pady=(0, 8))
            state["language"] = language

            ctk.CTkLabel(host, text=t("appearance", lang), font=ctk.CTkFont(weight="bold"), text_color=c["text"]).pack(anchor="w", padx=8, pady=(4, 4))
            appearance = ctk.CTkSegmentedButton(host, values=[t("dark", lang), t("light", lang)])
            appearance.set(t("dark", lang) if self.settings.data.get("appearance") == "dark" else t("light", lang))
            appearance.pack(fill="x", padx=8, pady=(0, 8))
            state["appearance"] = appearance

            labels = [THEME_LABELS[i] for i in THEME_IDS]
            theme_menu = ctk.CTkOptionMenu(host, values=labels)
            cur = self.settings.data.get("theme") or DEFAULT_THEME
            theme_menu.set(THEME_LABELS.get(cur, THEME_LABELS[DEFAULT_THEME]))
            theme_menu.pack(fill="x", padx=8, pady=(0, 8))
            state["theme"] = theme_menu

            potato = ctk.CTkCheckBox(host, text=t("potato", lang), text_color=c["text"])
            if self.settings.data.get("potato_mode"):
                potato.select()
            potato.pack(anchor="w", padx=8, pady=4)
            state["potato"] = potato

            tray = ctk.CTkCheckBox(host, text="Minimize ke system tray", text_color=c["text"])
            if self.settings.data.get("minimize_to_tray", True):
                tray.select()
            tray.pack(anchor="w", padx=8, pady=4)
            state["tray"] = tray

            startup = ctk.CTkCheckBox(host, text="Jalankan saat Windows start", text_color=c["text"])
            if self.settings.data.get("startup") or is_startup_enabled():
                startup.select()
            startup.pack(anchor="w", padx=8, pady=4)
            state["startup"] = startup

            start_menu = ctk.CTkCheckBox(host, text="Tampilkan di Start Menu", text_color=c["text"])
            if self.settings.data.get("start_menu_shortcut", True) or is_start_menu_installed():
                start_menu.select()
            start_menu.pack(anchor="w", padx=8, pady=4)
            state["start_menu"] = start_menu

            speed = ctk.CTkCheckBox(host, text="Speed check ringan (unduh kecil berkala)", text_color=c["text"])
            if self.settings.data.get("speed_check_enabled", True):
                speed.select()
            speed.pack(anchor="w", padx=8, pady=4)
            state["speed"] = speed

            check_upd = ctk.CTkCheckBox(host, text=t("check_updates_start", lang), text_color=c["text"])
            if self.settings.data.get("check_updates", True):
                check_upd.select()
            check_upd.pack(anchor="w", padx=8, pady=4)
            state["check_upd"] = check_upd

            ping_entry = ctk.CTkEntry(host)
            ping_entry.insert(0, ", ".join(self.settings.ping_targets()))
            ping_entry.pack(fill="x", padx=8, pady=(8, 8))
            state["ping"] = ping_entry

        self._settings_state = state

        def save() -> None:
            st = self._settings_state
            appearance = "dark" if st["appearance"].get() == t("dark", lang) else "light"
            language = "en" if st["language"].get() in {t("lang_en", "id"), t("lang_en", "en"), "English"} else "id"
            tid = next((k for k, v in THEME_LABELS.items() if v == st["theme"].get()), DEFAULT_THEME)
            targets = [p.strip() for p in st["ping"].get().replace(";", ",").split(",") if p.strip()]
            want_menu = bool(st["start_menu"].get())
            self.settings.update(
                appearance=appearance,
                theme=tid,
                language=language,
                potato_mode=bool(st["potato"].get()),
                minimize_to_tray=bool(st["tray"].get()),
                startup=bool(st["startup"].get()),
                start_menu_shortcut=want_menu,
                speed_check_enabled=bool(st["speed"].get()),
                check_updates=bool(st["check_upd"].get()),
                ping_targets=targets or ["1.1.1.1", "8.8.8.8"],
            )
            try:
                set_startup(bool(st["startup"].get()))
            except Exception as exc:
                self._log(f"startup warn: {exc}")
            try:
                if want_menu:
                    ensure_start_menu_shortcut()
                else:
                    remove_start_menu_shortcut()
            except Exception as exc:
                self._log(f"start menu warn: {exc}")
            self.reload_ui()

        self._open_overlay(t("settings_heading", lang), build, width=560, height=680, on_done=save)

    def reload_ui(self) -> None:
        self.close_overlay()
        self.lang = self.settings.lang()
        appearance = str(self.settings.data.get("appearance") or DEFAULT_APPEARANCE)
        theme = str(self.settings.data.get("theme") or DEFAULT_THEME)
        self.colors = resolve_theme(appearance, theme)
        ctk.set_appearance_mode(appearance)
        for child in self.winfo_children():
            child.destroy()
        self._overlay = None
        self.configure(fg_color=self.colors["bg"])
        self._build_menubar()
        self._build()
        self.refresh_adapters()

    def open_settings_folder(self) -> None:
        path = app_dir()
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(path)  # type: ignore[attr-defined]

    def show_howto(self) -> None:
        c = self.colors

        def build(host: ctk.CTkFrame) -> None:
            box = ctk.CTkTextbox(host, height=420, fg_color=c["panel2"], text_color=c["text"])
            box.pack(fill="both", expand=True, padx=4, pady=4)
            box.insert("end", t("howto_body", self.lang))
            box.configure(state="disabled")

        self._open_overlay(t("howto_title", self.lang), build)

    def show_about(self) -> None:
        c = self.colors
        repo = str(self.settings.data.get("github_repo") or DEFAULT_REPO)

        def build(host: ctk.CTkFrame) -> None:
            box = ctk.CTkTextbox(host, height=360, fg_color=c["panel2"], text_color=c["text"])
            box.pack(fill="both", expand=True, padx=4, pady=4)
            box.insert("end", t("about_body", self.lang, version=self.version, repo=repo))
            box.configure(state="disabled")

        self._open_overlay(t("about_title", self.lang), build, width=520, height=480)

    def show_audit(self) -> None:
        c = self.colors

        def build(host: ctk.CTkFrame) -> None:
            box = ctk.CTkTextbox(host, height=420, fg_color=c["panel2"], text_color=c["text"])
            box.pack(fill="both", expand=True, padx=4, pady=4)
            box.insert("end", "Memuat…\n")

            def work() -> None:
                rows = list_established()
                lines = [f"{r.process:20} pid={r.pid:<6} {r.local_address:16} → {r.remote_address}" for r in rows]
                text = "\n".join(lines) if lines else "(kosong)"
                self.after(0, lambda: (box.configure(state="normal"), box.delete("1.0", "end"), box.insert("end", text), box.configure(state="disabled")))

            threading.Thread(target=work, daemon=True).start()

        self._open_overlay("Audit koneksi", build, width=720, height=560)

    def _adapter_choice_labels(self) -> list[tuple[str, AdapterInfo]]:
        rows: list[tuple[str, AdapterInfo]] = []
        for i, a in enumerate(self.adapters):
            card = (self.card_a, self.card_b)[i] if i < 2 else None
            name = (card.label_var.get() if card else "") or a.alias
            rows.append((f"{name} · {a.ipv4}", a))
        return rows

    def _resolve_rule_adapter(self, rule: dict) -> AdapterInfo | None:
        prefer = str(rule.get("prefer") or "")
        key = str(rule.get("adapter_key") or "")
        if key:
            hit = next((a for a in self.adapters if a.key == key), None)
            if hit:
                return hit
        if prefer in {"ethernet", "wifi"}:
            return next((a for a in self.adapters if a.media == prefer), None)
        if self.adapters:
            return self.adapters[0]
        return None

    def _launch_via_adapter(self, path: str, adapter: AdapterInfo) -> None:
        if not self.admin:
            messagebox.showwarning(t("need_admin_title", self.lang), t("need_admin_body", self.lang))
            return
        others = [a.interface_index for a in self.adapters if a.interface_index != adapter.interface_index]
        apply_primary(adapter.interface_index, others)
        subprocess.Popen([path], shell=False)
        recent = [str(p) for p in (self.settings.data.get("launcher_recent") or []) if p]
        hist = [path] + [p for p in recent if p != path]
        self.settings.update(launcher_recent=hist[:8])
        label = self._label_for_adapter(adapter)
        self._log(f"Launcher: {Path(path).name} via {label}")
        self._notify("Darkbinary", f"Menjalankan {Path(path).name} lewat {label}")
        self.refresh_adapters()

    def _label_for_adapter(self, adapter: AdapterInfo) -> str:
        for card in (self.card_a, self.card_b):
            if card.adapter and card.adapter.key == adapter.key:
                text = card.label_var.get().strip()
                if text:
                    return text
        return adapter.alias

    def show_launcher(self) -> None:
        c = self.colors
        recent = [str(p) for p in (self.settings.data.get("launcher_recent") or []) if p][:6]
        rules = [r for r in (self.settings.data.get("launch_rules") or []) if isinstance(r, dict)]
        state: dict = {"path": recent[0] if recent else "", "rules_host": None}

        def build(host: ctk.CTkFrame) -> None:
            scroll = ctk.CTkScrollableFrame(host, fg_color="transparent")
            scroll.pack(fill="both", expand=True)

            ctk.CTkLabel(
                scroll,
                text="Per-app: simpan aturan (app → tautan), lalu jalankan 1 klik.\n"
                "(Prioritas metric Windows — belum bind socket per-process.)",
                text_color=c["muted"],
                wraplength=500,
                justify="left",
            ).pack(anchor="w", padx=8, pady=8)

            ctk.CTkLabel(scroll, text="Aturan tersimpan", font=ctk.CTkFont(weight="bold"), text_color=c["text"]).pack(
                anchor="w", padx=8, pady=(4, 2)
            )
            rules_box = ctk.CTkFrame(scroll, fg_color=c["panel2"], corner_radius=8)
            rules_box.pack(fill="x", padx=8, pady=4)
            state["rules_host"] = rules_box

            def refresh_rules() -> None:
                for child in rules_box.winfo_children():
                    child.destroy()
                current = [r for r in (self.settings.data.get("launch_rules") or []) if isinstance(r, dict)]
                if not current:
                    ctk.CTkLabel(rules_box, text="(belum ada — simpan dari form di bawah)", text_color=c["muted"]).pack(
                        anchor="w", padx=8, pady=8
                    )
                    return
                for rule in current:
                    row = ctk.CTkFrame(rules_box, fg_color="transparent")
                    row.pack(fill="x", padx=6, pady=4)
                    title = str(rule.get("name") or Path(str(rule.get("path") or "")).name or "App")
                    prefer = str(rule.get("prefer") or rule.get("adapter_key") or "?")
                    ctk.CTkLabel(row, text=f"{title}  →  {prefer}", anchor="w", text_color=c["text"]).pack(
                        side="left", fill="x", expand=True
                    )

                    def run_rule(r=rule) -> None:
                        path = str(r.get("path") or "")
                        adapter = self._resolve_rule_adapter(r)
                        if not path or not Path(path).is_file():
                            messagebox.showerror("Launcher", "File .exe tidak ditemukan.")
                            return
                        if not adapter:
                            messagebox.showwarning("Launcher", "Adapter untuk aturan ini tidak tersedia.")
                            return
                        try:
                            self._launch_via_adapter(path, adapter)
                            self.close_overlay()
                        except Exception as exc:
                            messagebox.showerror("Launcher", str(exc))

                    def del_rule(r=rule) -> None:
                        kept = [x for x in (self.settings.data.get("launch_rules") or []) if x is not r and x.get("id") != r.get("id")]
                        self.settings.update(launch_rules=kept)
                        refresh_rules()

                    ctk.CTkButton(row, text="Jalankan", width=80, fg_color=c["teal"], command=run_rule).pack(side="right", padx=2)
                    ctk.CTkButton(row, text="Hapus", width=70, fg_color=c["border"], command=del_rule).pack(side="right", padx=2)

            refresh_rules()

            ctk.CTkLabel(scroll, text="Tambah / jalankan sekali", font=ctk.CTkFont(weight="bold"), text_color=c["text"]).pack(
                anchor="w", padx=8, pady=(12, 2)
            )
            path_lbl = ctk.CTkLabel(
                scroll,
                text=state["path"] or "(belum pilih .exe)",
                text_color=c["text"],
                wraplength=500,
                justify="left",
            )
            path_lbl.pack(anchor="w", padx=8)

            def set_path(p: str) -> None:
                state["path"] = p
                path_lbl.configure(text=p)

            def browse() -> None:
                p = filedialog.askopenfilename(filetypes=[("Executable", "*.exe")])
                if p:
                    set_path(p)

            ctk.CTkButton(scroll, text="Pilih .exe", command=browse).pack(anchor="w", padx=8, pady=(8, 4))
            if recent:
                ctk.CTkLabel(scroll, text="Terakhir:", text_color=c["muted"]).pack(anchor="w", padx=8, pady=(6, 2))
                for item in recent:
                    ctk.CTkButton(
                        scroll, text=Path(item).name, fg_color=c["panel2"], anchor="w", command=lambda p=item: set_path(p)
                    ).pack(fill="x", padx=8, pady=2)

            choices = self._adapter_choice_labels()
            labels = [x[0] for x in choices] or ["(tidak ada adapter)"]
            ctk.CTkLabel(scroll, text="Jalur tautan:", text_color=c["muted"]).pack(anchor="w", padx=8, pady=(10, 2))
            menu = ctk.CTkOptionMenu(scroll, values=labels)
            menu.set(labels[0])
            menu.pack(fill="x", padx=8, pady=4)

            name_entry = ctk.CTkEntry(scroll, placeholder_text="Nama aturan (opsional)")
            name_entry.pack(fill="x", padx=8, pady=6)

            def selected_adapter() -> AdapterInfo | None:
                if not choices:
                    return None
                idx = labels.index(menu.get()) if menu.get() in labels else 0
                return choices[min(idx, len(choices) - 1)][1]

            def launch() -> None:
                path = state["path"]
                adapter = selected_adapter()
                if not path or not adapter:
                    return
                try:
                    self._launch_via_adapter(path, adapter)
                    self.close_overlay()
                except Exception as exc:
                    messagebox.showerror("Launcher", str(exc))

            def save_rule() -> None:
                path = state["path"]
                adapter = selected_adapter()
                if not path or not adapter:
                    messagebox.showwarning("Launcher", "Pilih .exe dan tautan dulu.")
                    return
                rule = {
                    "id": str(uuid.uuid4())[:8],
                    "name": (name_entry.get().strip() or Path(path).stem),
                    "path": path,
                    "adapter_key": adapter.key,
                    "prefer": adapter.media,
                }
                current = [r for r in (self.settings.data.get("launch_rules") or []) if isinstance(r, dict)]
                current = [r for r in current if r.get("path") != path]
                current.insert(0, rule)
                self.settings.update(launch_rules=current[:20])
                refresh_rules()
                self._log(f"Aturan per-app disimpan: {rule['name']} → {adapter.media}")

            row = ctk.CTkFrame(scroll, fg_color="transparent")
            row.pack(fill="x", padx=8, pady=12)
            ctk.CTkButton(row, text="Simpan aturan", fg_color=c["panel2"], command=save_rule).pack(side="left", padx=(0, 6))
            ctk.CTkButton(row, text="Jalankan", fg_color=c["teal"], command=launch).pack(side="left")

        self._open_overlay("Launcher per-app", build, width=580, height=620)

    def _on_mode_change(self, value: str) -> None:
        if value == t("mode_perapp", self.lang):
            self._auto_mode = False
            self.settings.update(auto_mode=False, ui_mode="perapp")
            self._log("Mode: Per-app")
            self._set_status("Mode Per-app — pilih .exe dan jalur tautan")
            self.show_launcher()
            return
        self._auto_mode = value == t("mode_auto", self.lang)
        self.settings.update(auto_mode=self._auto_mode, ui_mode="auto" if self._auto_mode else "manual")
        self._log(f"Mode: {'Otomatis' if self._auto_mode else 'Manual'}")
        self._set_status("Mode Otomatis aktif" if self._auto_mode else "Mode Manual")

    def apply_profile(self, pid: str) -> None:
        profile = profile_by_id(pid)
        if not profile:
            return
        self.settings.update(active_profile=pid, potato_mode=profile.potato)
        self._log(f"Profil: {profile.label_id}")
        if not self.adapters:
            self.refresh_adapters()
            return
        target: AdapterInfo | None = None
        if profile.prefer_media in {"ethernet", "wifi"}:
            target = next((a for a in self.adapters if a.media == profile.prefer_media), None)
        if target is None:
            # best score later; for now first adapter
            target = self.adapters[0]
        if self.admin and target:
            self.set_primary(target)
        else:
            self._set_status(f"{profile.label_id} — butuh Admin untuk ganti jalur")
            messagebox.showinfo(profile.label_id, profile.description_id if self.lang == "id" else profile.description_en)

    def pick_custom_logo(self, adapter: AdapterInfo) -> None:
        path = filedialog.askopenfilename(filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.webp")])
        if not path:
            return
        logos = dict(self.settings.data.get("custom_logos") or {})
        logos[adapter.key] = path
        self.settings.update(custom_logos=logos)
        for card in (self.card_a, self.card_b):
            if card.adapter and card.adapter.key == adapter.key:
                card.set_badge_from_path(Path(path), card.provider_id)
        self._log(f"Logo kustom: {adapter.alias}")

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

    def _notify(self, title: str, message: str) -> None:
        self._log(f"{title}: {message}")
        try:
            if self._tray_icon is not None:
                self._tray_icon.notify(message, title)
        except Exception:
            pass

    def refresh_adapters(self) -> None:
        if self._busy:
            return
        self._busy = True
        self._set_status(t("loading_adapters", self.lang))

        def work() -> None:
            err = None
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
            self._set_status(err)
            self._notify("Darkbinary", f"Gagal memuat tautan: {err}")
            return
        new_keys = {a.key for a in adapters}
        if self._known_adapter_keys:
            lost = self._known_adapter_keys - new_keys
            gained = new_keys - self._known_adapter_keys
            if lost:
                self._notify("Tautan hilang", "Salah satu koneksi tidak terdeteksi. Cek kabel/Wi‑Fi.")
                self._log(f"Adapter hilang: {', '.join(sorted(lost))}")
            if gained:
                self._log(f"Adapter baru: {', '.join(sorted(gained))}")
        self._known_adapter_keys = new_keys
        self.adapters = adapters
        if self.snapshot is None and adapters:
            try:
                self.snapshot = capture_metrics([a.interface_index for a in adapters])
            except Exception:
                pass
        defaults = assign_router_labels(adapters, self.lang)
        for card in (self.card_a, self.card_b):
            card.clear()
        for i, adapter in enumerate(adapters[:2]):
            # Label kartu = Router LAN/Wi-Fi N (netral). Logo provider = ASN, terpisah.
            saved = self.settings.get_label(adapter.key, "")
            label = saved or defaults.get(adapter.key) or adapter.suggested_label(lang=self.lang, index=i + 1)
            (self.card_a, self.card_b)[i].bind_adapter(adapter, label)
        count = len(adapters)
        self._set_status(t("links_none", self.lang) if count == 0 else t("links_detected", self.lang, count=count))
        self._log(f"Refresh: {count}")
        self._refresh_tray_menu()
        if adapters:
            threading.Thread(target=self._probe_isps, daemon=True).start()

    def _probe_isps(self) -> None:
        from app.net.isp_detect import clear_isp_cache

        clear_isp_cache()
        customs = dict(self.settings.data.get("custom_logos") or {})
        for card in (self.card_a, self.card_b):
            adapter = card.adapter
            if not adapter:
                continue
            try:
                # Label user TIDAK dipakai untuk logo — hanya IP/ASN
                probe = probe_adapter_isp(
                    ipv4=adapter.ipv4,
                    media=adapter.media,
                    alias=adapter.alias,
                    description=adapter.description,
                    label="",
                )
                custom = Path(customs[adapter.key]) if adapter.key in customs else None
                self.after(
                    0,
                    lambda c=card, p=probe, custom=custom: c.apply_isp(
                        p.provider.id,
                        p.isp_name or p.provider.name,
                        p.public_ip,
                        custom,
                        as_text=p.as_text,
                        org=p.org or p.raw_isp,
                    ),
                )
                self.after(
                    0,
                    lambda p=probe, a=adapter: self._log(
                        f"ISP {a.alias}: {p.isp_name} [{p.provider.id}] ({p.source})"
                        + (f" ip={p.public_ip}" if p.public_ip else "")
                        + (f" {p.as_text}" if p.as_text else "")
                    ),
                )
            except Exception as exc:  # noqa: BLE001
                self.after(0, lambda e=exc: self._log(f"ISP probe warn: {e}"))

    def rename_adapter(self, adapter: AdapterInfo, label: str) -> None:
        defaults = assign_router_labels(self.adapters, self.lang)
        clean = label.strip() or defaults.get(adapter.key) or adapter.suggested_label(lang=self.lang)
        self.settings.set_label(adapter.key, clean)
        self._set_status(t("label_saved", self.lang, label=clean))
        for card in (self.card_a, self.card_b):
            if card.adapter and card.adapter.key == adapter.key:
                card.bind_adapter(adapter, clean)
        threading.Thread(target=self._probe_isps, daemon=True).start()

    def set_primary(self, adapter: AdapterInfo) -> None:
        if not self.admin:
            messagebox.showwarning(t("need_admin_title", self.lang), t("need_admin_body", self.lang))
            return
        live = next((a for a in self.adapters if a.key == adapter.key), None)
        if live is None:
            messagebox.showwarning(
                "Tautan hilang",
                "Adapter itu sudah tidak tersedia. Refresh tautan dulu.",
            )
            self.refresh_adapters()
            return
        adapter = live
        if self._busy:
            return
        label = self.settings.get_label(adapter.key, "") or adapter.alias
        if not messagebox.askyesno(
            t("confirm_primary_title", self.lang),
            t("confirm_primary_body", self.lang, label=label, alias=adapter.alias, ip=adapter.ipv4),
        ):
            return
        self._busy = True
        others = [a.interface_index for a in self.adapters if a.interface_index != adapter.interface_index]

        def work() -> None:
            err = None
            logs: list[str] = []
            try:
                logs = apply_primary(adapter.interface_index, others)
                self._failover.note_switch(adapter.interface_index)
            except Exception as exc:  # noqa: BLE001
                err = str(exc)
            self.after(0, lambda: self._on_primary_done(label, logs, err))

        threading.Thread(target=work, daemon=True).start()

    def _on_primary_done(self, label: str, logs: list[str], err: str | None) -> None:
        self._busy = False
        for line in logs:
            self._log(line)
        if err:
            messagebox.showerror("Error", err)
            return
        self._notify("Darkbinary", f"Jalur utama: {label}")
        self.refresh_adapters()

    def revert(self) -> None:
        if not self.admin:
            messagebox.showwarning(t("need_admin_title", self.lang), t("need_admin_body", self.lang))
            return
        if not self.snapshot or not self.snapshot.metrics:
            messagebox.showinfo(t("revert_title", self.lang), t("no_snapshot", self.lang))
            return
        if not messagebox.askyesno(t("revert_title", self.lang), t("revert_body", self.lang)):
            return
        self._busy = True
        snap = self.snapshot

        def work() -> None:
            err = None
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
            messagebox.showerror("Error", err)
            return
        self.refresh_adapters()

    def export_logs(self) -> None:
        path = export_action_log(self.action_log)
        self._log(f"Export log: {path}")
        messagebox.showinfo("Export", str(path))

    def export_health(self) -> None:
        rows = []
        for card in (self.card_a, self.card_b):
            if not card.adapter:
                continue
            h = card._last_health
            rows.append(
                {
                    "label": card.label_var.get(),
                    "media": card.adapter.media,
                    "ipv4": card.adapter.ipv4,
                    "public_ip": card.public_ip,
                    "provider": card.provider_name,
                    "latency_ms": "" if not h or h.latency_ms is None else f"{h.latency_ms:.1f}",
                    "jitter_ms": "" if not h or h.jitter_ms is None else f"{h.jitter_ms:.1f}",
                    "loss_pct": "" if not h else f"{h.loss_pct:.0f}",
                    "score": f"{card.score:.1f}",
                }
            )
        path = export_health_report(rows)
        self._log(f"Export health: {path}")
        messagebox.showinfo("Export", str(path))

    def check_updates(self) -> None:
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
            self.after(0, self._check_updates_done, None, f"https://github.com/{repo}/releases", str(e), "", "")

    def _check_updates_done(self, remote, url, error, setup_url="", zip_url="") -> None:
        if error and remote is None:
            if error == "NO_RELEASE":
                messagebox.showinfo("Update", f"Belum ada release.\nVersi sekarang: v{self.version}")
            else:
                if messagebox.askyesno("Update", f"Gagal cek update:\n{error}\n\nBuka halaman Releases?"):
                    webbrowser.open(url)
            return
        remote = remote or ""
        if remote and version_tuple(remote) > version_tuple(self.version):
            kind = classify_bump(self.version, remote)
            if kind == "major":
                body = (
                    f"Update BESAR tersedia\n\n"
                    f"Sekarang: v{self.version}\nTerbaru: v{remote}\n\n"
                    f"Ada perubahan penting — disarankan baca Changelog dulu.\n"
                    f"Unduh portable sekarang?"
                )
            elif kind == "minor":
                body = (
                    f"Fitur baru (minor)\n\n"
                    f"Sekarang: v{self.version}\nTerbaru: v{remote}\n\n"
                    f"Alur tetap sama — unduh & ganti folder portable seperti biasa?\n"
                    f"(Mekanisme sama seperti update minor Darklyra.)"
                )
            else:
                body = (
                    f"Perbaikan / patch\n\n"
                    f"Sekarang: v{self.version}\nTerbaru: v{remote}\n\n"
                    f"Unduh update sekarang?"
                )
            if messagebox.askyesno("Update Darkbinary", body):
                asset = setup_url or zip_url
                if not asset:
                    messagebox.showinfo("Update", "Release belum punya file portable/installer.")
                    webbrowser.open(url)
                    return
                if kind == "major" and messagebox.askyesno(
                    "Changelog",
                    "Buka Changelog / Releases di browser sebelum mengunduh?",
                ):
                    webbrowser.open(url)
                self._set_status(f"Mengunduh v{remote}…")
                threading.Thread(
                    target=self._download_update_worker,
                    args=(asset, bool(setup_url), remote),
                    daemon=True,
                ).start()
            elif messagebox.askyesno("Update", "Buka halaman Releases saja?"):
                webbrowser.open(url)
        else:
            remote_bit = f" (remote: v{remote})" if remote else ""
            messagebox.showinfo("Update", f"Sudah versi terbaru.\n\nv{self.version}{remote_bit}")

    def _download_update_worker(self, url: str, is_setup: bool, remote: str) -> None:
        try:
            dest = download_asset(url, remote=remote)
            self.after(0, self._download_update_done, dest, is_setup, None)
        except Exception as e:  # noqa: BLE001
            self.after(0, self._download_update_done, None, is_setup, str(e))

    def _download_update_done(self, path, is_setup, error) -> None:
        if error or path is None:
            messagebox.showerror("Update", f"Gagal mengunduh:\n{error or 'unknown'}")
            return
        path = Path(path)
        if is_setup:
            if messagebox.askyesno(
                "Update",
                f"Unduhan siap:\n{path}\n\nJalankan installer sekarang?\nAplikasi akan ditutup.",
            ):
                try:
                    subprocess.Popen([str(path)], shell=False)
                except Exception as exc:  # noqa: BLE001
                    messagebox.showerror("Update", str(exc))
                    return
                self._force_quit()
            return
        # Portable ZIP — buka folder (pola Darklyra), user extract sendiri
        if messagebox.askyesno(
            "Update",
            f"Portable ZIP siap:\n{path}\n\n"
            "Buka folder unduhan? Extract ZIP lalu ganti folder Darkbinary lama.",
        ):
            try:
                os.startfile(path.parent)  # type: ignore[attr-defined]
            except OSError:
                webbrowser.open(path.parent.as_uri())

    def _maybe_check_updates_silent(self) -> None:
        if not self.settings.data.get("check_updates", True):
            return

        def work() -> None:
            try:
                data = fetch_latest(str(self.settings.data.get("github_repo") or DEFAULT_REPO))
                tag, *_ = pick_assets(data)
                if tag and version_tuple(tag) > version_tuple(self.version):
                    self.after(0, lambda: self._on_update_available(tag))
            except Exception:
                return

        threading.Thread(target=work, daemon=True).start()

    def _on_update_available(self, tag: str) -> None:
        self._update_available = tag
        self._set_status(f"Update v{tag} tersedia")
        self._notify("Update tersedia", f"Darkbinary v{tag} — cek dari tray atau menu Bantuan")
        self._refresh_tray_menu()

    def _start_health_loop(self) -> None:
        def loop() -> None:
            while not self._health_stop.is_set():
                if self._health_running:
                    self._health_stop.wait(1.0)
                    continue
                adapters = [a for a in list(self.adapters)[:2] if a.ipv4]
                if not adapters:
                    self._health_stop.wait(self.settings.health_interval())
                    continue
                self._health_running = True
                try:
                    results = check_many([(a.interface_index, a.ipv4) for a in adapters], self.settings.ping_targets())
                    # Abaikan hasil jika daftar adapter sudah berubah total
                    self.after(0, lambda r=results, keys={a.key for a in adapters}: self._apply_health_safe(r, keys))
                finally:
                    self._health_running = False
                self._health_stop.wait(self.settings.health_interval())

        threading.Thread(target=loop, daemon=True).start()

    def _apply_health_safe(self, results: dict[int, HealthResult], expected_keys: set[str]) -> None:
        live = {a.key for a in self.adapters}
        if expected_keys and not (expected_keys & live):
            # Semua adapter sample sudah hilang — skip batch ini
            return
        self._apply_health(results)

    def _apply_health(self, results: dict[int, HealthResult]) -> None:
        scores: dict[int, float] = {}
        now = time.time()
        for card in (self.card_a, self.card_b):
            if card.adapter and card.adapter.interface_index in results and card.adapter.key in {
                a.key for a in self.adapters
            }:
                result = results[card.adapter.interface_index]
                card.set_health(result)
                scores[card.adapter.interface_index] = card.score
                try:
                    append_sample(
                        HistorySample(
                            ts=now,
                            key=card.adapter.key,
                            label=card.label_var.get() or card.adapter.alias,
                            latency_ms=result.latency_ms,
                            jitter_ms=result.jitter_ms,
                            loss_pct=result.loss_pct,
                            score=card.score,
                            mbps=card.last_mbps,
                        )
                    )
                except Exception:
                    pass
        if now - self._history_prune_at > 1800:
            self._history_prune_at = now
            threading.Thread(target=prune_old, daemon=True).start()

        # Speed check berkala (ringan) — jangan tiap ping
        if (
            self.settings.data.get("speed_check_enabled", True)
            and not self._speed_running
            and now - self._last_speed_at >= float(self.settings.data.get("speed_check_every_sec") or 300)
        ):
            self._last_speed_at = now
            threading.Thread(target=self._speed_check_worker, daemon=True).start()

        if self._auto_mode and self.admin and scores:
            current = None
            current_adapter = None
            if self.adapters:
                current_adapter = min(
                    self.adapters, key=lambda a: a.metric if a.metric is not None else 9999
                )
                current = current_adapter.interface_index
            suggestion = self._failover.suggest(scores, current)
            if suggestion is not None:
                target = next((a for a in self.adapters if a.interface_index == suggestion), None)
                # Pastikan target masih hidup di daftar terkini
                if target is None or target.key not in {a.key for a in self.adapters}:
                    self._log("Failover dibatalkan — target adapter hilang")
                elif target:
                    others = [a.interface_index for a in self.adapters if a.interface_index != target.interface_index]
                    try:
                        from_label = self._label_for_adapter(current_adapter) if current_adapter else "?"
                        to_label = self._label_for_adapter(target)
                        from_score = scores.get(current, 0.0) if current is not None else 0.0
                        to_score = scores.get(target.interface_index, 0.0)
                        apply_primary(target.interface_index, others)
                        self._failover.note_switch(target.interface_index)
                        msg = f"{from_label} (skor {from_score:.0f}) → {to_label} (skor {to_score:.0f})"
                        self._notify("Failover otomatis", msg)
                        self._log(f"Failover: {msg}")
                        self.refresh_adapters()
                        self._refresh_tray_menu()
                    except Exception as exc:
                        self._log(f"Failover gagal: {exc}")

    def _speed_check_worker(self) -> None:
        self._speed_running = True
        try:
            updates: list[tuple[str, float | None, str]] = []
            for card in (self.card_a, self.card_b):
                if not card.adapter or not card.adapter.ipv4:
                    continue
                result = quick_download_mbps(card.adapter.ipv4)
                updates.append((card.adapter.key, result.mbps, result.detail))
            self.after(0, lambda u=updates: self._apply_speed_results(u))
        finally:
            self._speed_running = False

    def _apply_speed_results(self, updates: list[tuple[str, float | None, str]]) -> None:
        for key, mbps, detail in updates:
            for card in (self.card_a, self.card_b):
                if card.adapter and card.adapter.key == key:
                    card.last_mbps = mbps
                    if card._last_health is not None:
                        card.set_health(card._last_health)
                    if mbps is not None:
                        self._log(f"Speed {card.label_var.get() or key}: ~{mbps:.1f} Mbps ({detail})")
                    else:
                        self._log(f"Speed {card.label_var.get() or key}: gagal ({detail})")

    def run_speed_check_now(self) -> None:
        if self._speed_running:
            self._set_status("Speed check masih berjalan…")
            return
        self._set_status("Speed check ringan…")
        self._last_speed_at = time.time()
        threading.Thread(target=self._speed_check_worker, daemon=True).start()

    def show_health_history(self) -> None:
        c = self.colors
        hours = float(self.settings.data.get("history_hours") or 24)

        def build(host: ctk.CTkFrame) -> None:
            box = ctk.CTkTextbox(host, height=420, fg_color=c["panel2"], text_color=c["text"])
            box.pack(fill="both", expand=True, padx=4, pady=4)
            lines = [f"Riwayat health (≈{hours:.0f} jam terakhir)\n"]
            keys = []
            for card in (self.card_a, self.card_b):
                if card.adapter:
                    keys.append((card.adapter.key, card.label_var.get() or card.adapter.alias))
            if not keys:
                # fallback: baca semua key dari file
                samples = load_samples(hours=hours)
                keys = sorted({(s.key, s.label) for s in samples})
            if not keys:
                lines.append("Belum ada data. Biarkan monitor jalan dulu.")
            for key, label in keys:
                samples = load_samples(hours=hours, key=key)
                stats = summarize(samples)
                lines.append(f"—— {label} ——")
                if not stats.get("count"):
                    lines.append("  (kosong)\n")
                    continue
                lines.append(f"  sampel: {stats['count']}")
                lines.append(f"  latency rata2: {stats.get('avg_latency')} ms (max {stats.get('max_latency')})")
                lines.append(f"  skor rata2: {stats.get('avg_score')} (min {stats.get('min_score')})")
                lines.append(f"  loss rata2: {stats.get('avg_loss')}%")
                lines.append(f"  down: {stats.get('down_pct')}%")
                if stats.get("avg_mbps") is not None:
                    lines.append(f"  speed rata2: {stats.get('avg_mbps')} Mbps")
                # cuplikan 8 sampel terakhir
                tail = samples[-8:]
                lines.append("  terakhir:")
                for s in tail:
                    ts = datetime.fromtimestamp(s.ts).strftime("%H:%M:%S")
                    lat = f"{s.latency_ms:.0f}ms" if s.latency_ms is not None else "—"
                    spd = f" {s.mbps:.1f}Mbps" if s.mbps is not None else ""
                    lines.append(f"    {ts}  lat {lat}  skor {s.score:.0f}  loss {s.loss_pct:.0f}%{spd}")
                lines.append("")
            box.insert("end", "\n".join(lines))
            box.configure(state="disabled")

        self._open_overlay("Riwayat health", build, width=640, height=560)

    def _ensure_start_menu(self) -> None:
        if not self.settings.data.get("start_menu_shortcut", True):
            return
        try:
            path = ensure_start_menu_shortcut()
            self._log(f"Start Menu: {path}")
        except Exception as exc:
            self._log(f"Start Menu warn: {exc}")

    def _on_admin_chip(self) -> None:
        if self.admin:
            messagebox.showinfo(t("admin_on", self.lang), "Sudah berjalan sebagai administrator.")
            return
        if not messagebox.askyesno(
            t("need_admin_title", self.lang),
            "Buka ulang Darkbinary sebagai Administrator?\n\n"
            "UAC akan memakai icon Darkbinary.exe (bukan Python) bila exe tersedia.",
        ):
            return
        ok, detail = relaunch_as_admin()
        if ok:
            self._log(detail)
            # Tutup instance non-admin; instance elevated akan muncul
            self._force_quit()
            return
        # UAC cancel / gagal — tetap di mode biasa
        self._log(detail)
        if "dibatalkan" in detail.lower():
            self._set_status(detail)
        else:
            messagebox.showwarning(t("need_admin_title", self.lang), detail)

    def _setup_tray(self) -> None:
        if not self.settings.data.get("minimize_to_tray", True):
            return
        try:
            import pystray
            from PIL import Image as PILImage
        except ImportError:
            self._log("pystray belum terpasang — tray nonaktif")
            return
        icon_path = _assets_dir() / "app_icon.png"
        image = PILImage.open(icon_path) if icon_path.exists() else PILImage.new("RGB", (64, 64), "#0EA5E9")
        self._tray_icon = pystray.Icon("Darkbinary", image, "Darkbinary", self._build_tray_menu())
        threading.Thread(target=self._tray_icon.run, daemon=True).start()

    def _build_tray_menu(self):
        import pystray

        def show(_icon=None, _item=None) -> None:
            self.after(0, self._show_from_tray)

        def quit_app(_icon=None, _item=None) -> None:
            self.after(0, self._force_quit)

        def revert(_icon=None, _item=None) -> None:
            self.after(0, self.revert)

        def make_primary(adapter_key: str, snapshot: AdapterInfo):
            def _run(_icon=None, _item=None, key=adapter_key, snap=snapshot) -> None:
                def _safe() -> None:
                    live = next((a for a in self.adapters if a.key == key), None)
                    if live is None:
                        self._notify("Tautan hilang", "Adapter sudah tidak ada — refresh dulu.")
                        self.refresh_adapters()
                        return
                    self.set_primary(live or snap)

                self.after(0, _safe)

            return _run

        def check_upd(_icon=None, _item=None) -> None:
            self.after(0, self.check_updates)

        items: list = [pystray.MenuItem("Tampilkan Darkbinary", show, default=True)]
        if self.adapters:
            items.append(pystray.Menu.SEPARATOR)
            for adapter in self.adapters[:2]:
                label = self._label_for_adapter(adapter)
                items.append(pystray.MenuItem(f"Pakai: {label}", make_primary(adapter.key, adapter)))
            items.append(pystray.MenuItem("Pulihkan default", revert))
        items.append(pystray.Menu.SEPARATOR)
        upd_label = (
            f"Cek update… (v{self._update_available} tersedia)"
            if self._update_available
            else "Cek update…"
        )
        items.append(pystray.MenuItem(upd_label, check_upd))
        items.append(pystray.MenuItem("Keluar", quit_app))
        return pystray.Menu(*items)

    def _refresh_tray_menu(self) -> None:
        if self._tray_icon is None:
            return
        try:
            self._tray_icon.menu = self._build_tray_menu()
            self._tray_icon.update_menu()
        except Exception:
            pass

    def _show_from_tray(self) -> None:
        self.deiconify()
        self.lift()
        self.focus_force()

    def _on_close_request(self) -> None:
        if self.settings.data.get("minimize_to_tray", True) and self._tray_icon is not None and not self._closing:
            self.withdraw()
            self._notify("Darkbinary", "Berjalan di system tray")
            return
        self._force_quit()

    def _force_quit(self) -> None:
        self._closing = True
        try:
            self.settings.update(window_geometry=self.geometry(), auto_mode=self._auto_mode)
        except Exception:
            pass
        self._health_stop.set()
        try:
            if self._tray_icon is not None:
                self._tray_icon.stop()
        except Exception:
            pass
        self.destroy()
