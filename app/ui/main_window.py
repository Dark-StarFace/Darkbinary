from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
import urllib.error
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import messagebox
from typing import Callable, Optional

import customtkinter as ctk
from PIL import Image

from app import __version__, read_version
from app.i18n import t
from app.net.adapters import AdapterInfo, discover_adapters
from app.net.health import HealthResult, check_many
from app.net.privilege import is_admin
from app.net.routes import MetricSnapshot, apply_primary, capture_metrics, restore_metrics
from app.providers import detect_provider, ensure_provider_badges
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
        self._last_health: HealthResult | None = None
        self._badge_img: ctk.CTkImage | None = None

        self.label_var = ctk.StringVar(value="—")
        self.meta_var = ctk.StringVar(value=t("adapter_empty_hint", lang))
        self.provider_var = ctk.StringVar(value="")
        self.health_var = ctk.StringVar(value=t("health_idle", lang))
        self.metric_var = ctk.StringVar(value=t("metric", lang, value="—"))

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(14, 6))

        self.badge = ctk.CTkLabel(top, text="", width=36, height=36)
        self.badge.pack(side="left", padx=(0, 8))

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
            text=t("save_label", lang),
            width=110,
            fg_color=colors["teal"],
            hover_color=colors["teal_hover"],
            command=self._save_label,
        )
        self.save_btn.pack(side="right")

        self.provider_lbl = ctk.CTkLabel(
            self, textvariable=self.provider_var, justify="left", anchor="w", text_color=colors["teal"]
        )
        self.provider_lbl.pack(fill="x", padx=14, pady=(0, 2))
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
            text=t("use_primary", lang),
            fg_color=colors["teal_deep"],
            hover_color=colors["teal_hover"],
            command=self._set_primary,
        )
        self.primary_btn.pack(side="left")

    def apply_lang(self, lang: str) -> None:
        self.lang = lang
        self.save_btn.configure(text=t("save_label", lang))
        self.primary_btn.configure(text=t("use_primary", lang))
        if self.adapter is None:
            self.meta_var.set(t("adapter_empty_hint", lang))
            self.label_var.set(t("adapter_empty", lang))
            self.health_var.set(t("health_idle", lang))

    def apply_colors(self, colors: ThemeColors) -> None:
        self.colors = colors
        self.configure(fg_color=colors["panel"], border_color=colors["border"])
        self.title.configure(fg_color=colors["panel2"], border_color=colors["border"], text_color=colors["text"])
        self.save_btn.configure(fg_color=colors["teal"], hover_color=colors["teal_hover"])
        self.provider_lbl.configure(text_color=colors["teal"])
        self.meta_lbl.configure(text_color=colors["muted"])
        self.metric_lbl.configure(text_color=colors["muted"])
        self.primary_btn.configure(fg_color=colors["teal_deep"], hover_color=colors["teal_hover"])

    def _save_label(self) -> None:
        if self.adapter:
            self.on_rename(self.adapter, self.label_var.get())

    def _set_primary(self) -> None:
        if self.adapter:
            self.on_set_primary(self.adapter)

    def _set_badge(self, provider_id: str) -> None:
        badge_dir = _assets_dir() / "providers"
        ensure_provider_badges(badge_dir)
        path = badge_dir / f"{provider_id}.png"
        if not path.exists():
            path = badge_dir / "unknown.png"
        try:
            img = Image.open(path)
            self._badge_img = ctk.CTkImage(light_image=img, dark_image=img, size=(36, 36))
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
        provider = detect_provider(label, adapter.alias, adapter.description)
        self._set_badge(provider.id)
        if provider.id != "unknown":
            self.provider_var.set(provider.name)
        else:
            self.provider_var.set(t("provider_unknown", self.lang))
        self.meta_var.set(
            f"{media} · {adapter.alias}\n"
            f"{adapter.description}\n"
            f"IP {adapter.ipv4}  ·  GW {adapter.gateway}  ·  MAC …{mac}"
        )
        self.metric_var.set(
            t("metric", self.lang, value=adapter.metric if adapter.metric is not None else "—")
        )
        self.primary_btn.configure(state="normal")

    def clear(self) -> None:
        self.adapter = None
        self._last_health = None
        self.label_var.set(t("adapter_empty", self.lang))
        self.provider_var.set("")
        self.meta_var.set(t("adapter_empty_hint", self.lang))
        self.health_var.set(t("health_idle", self.lang))
        self.metric_var.set(t("metric", self.lang, value="—"))
        self.health_label.configure(text_color=self.colors["muted"])
        self.primary_btn.configure(state="disabled")
        self.badge.configure(image=None, text="")

    def set_health(self, result: HealthResult | None, loading: bool = False) -> None:
        c = self.colors
        if loading:
            # Jangan blank-kan hasil lama — hanya hint ringan kalau belum ada data
            if self._last_health is None:
                self.health_var.set(t("health_checking", self.lang))
                self.health_label.configure(text_color=c["muted"])
            return
        if result is None:
            self.health_var.set(t("health_idle", self.lang))
            self.health_label.configure(text_color=c["muted"])
            return
        self._last_health = result
        lat = f"{result.latency_ms:.0f} ms" if result.latency_ms is not None else "—"
        jit = f"{result.jitter_ms:.0f} ms" if result.jitter_ms is not None else "—"
        self.health_var.set(
            f"Health: {result.status}  ·  {lat}  ·  jitter {jit}  ·  loss {result.loss_pct:.0f}%"
        )
        color = {"Baik": c["ok"], "Lemah": c["warn"], "Mati": c["bad"]}.get(result.status, c["muted"])
        self.health_label.configure(text_color=color)


class SettingsWindow(ctk.CTkToplevel):
    def __init__(self, master: "DarkbinaryApp") -> None:
        super().__init__(master)
        self.master_app = master
        lang = master.lang
        colors = master.colors
        self.title(t("settings_title", lang))
        self.geometry("520x580")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()
        self.configure(fg_color=colors["bg"])

        ctk.CTkLabel(
            self, text=t("settings_heading", lang), font=ctk.CTkFont(size=22, weight="bold"), text_color=colors["text"]
        ).pack(anchor="w", padx=20, pady=(18, 8))

        form = ctk.CTkFrame(self, fg_color=colors["panel"], corner_radius=12)
        form.pack(fill="both", expand=True, padx=20, pady=(0, 12))

        ctk.CTkLabel(form, text=t("language", lang), font=ctk.CTkFont(weight="bold"), text_color=colors["text"]).pack(
            anchor="w", padx=16, pady=(14, 4)
        )
        self.language = ctk.CTkSegmentedButton(form, values=[t("lang_id", lang), t("lang_en", lang)])
        self.language.set(t("lang_id", lang) if lang == "id" else t("lang_en", lang))
        self.language.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkLabel(form, text=t("appearance", lang), font=ctk.CTkFont(weight="bold"), text_color=colors["text"]).pack(
            anchor="w", padx=16, pady=(4, 4)
        )
        self.appearance = ctk.CTkSegmentedButton(form, values=[t("dark", lang), t("light", lang)], command=self._on_appearance)
        self.appearance.set(t("dark", lang) if master.settings.data.get("appearance") == "dark" else t("light", lang))
        self.appearance.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkLabel(form, text=t("theme_color", lang), font=ctk.CTkFont(weight="bold"), text_color=colors["text"]).pack(
            anchor="w", padx=16, pady=(4, 4)
        )
        labels = [THEME_LABELS[i] for i in THEME_IDS]
        self.theme_menu = ctk.CTkOptionMenu(form, values=labels, command=self._on_theme)
        cur = master.settings.data.get("theme") or DEFAULT_THEME
        self.theme_menu.set(THEME_LABELS.get(cur, THEME_LABELS[DEFAULT_THEME]))
        self.theme_menu.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkLabel(form, text=t("monitor", lang), font=ctk.CTkFont(weight="bold"), text_color=colors["text"]).pack(
            anchor="w", padx=16, pady=(8, 4)
        )
        self.potato = ctk.CTkCheckBox(form, text=t("potato", lang), text_color=colors["text"])
        if master.settings.data.get("potato_mode"):
            self.potato.select()
        self.potato.pack(anchor="w", padx=16, pady=(0, 8))

        ctk.CTkLabel(form, text=t("ping_targets", lang), text_color=colors["muted"]).pack(anchor="w", padx=16)
        self.ping_entry = ctk.CTkEntry(form)
        self.ping_entry.insert(0, ", ".join(master.settings.ping_targets()))
        self.ping_entry.pack(fill="x", padx=16, pady=(2, 10))

        ctk.CTkLabel(form, text=t("updates", lang), font=ctk.CTkFont(weight="bold"), text_color=colors["text"]).pack(
            anchor="w", padx=16, pady=(8, 4)
        )
        self.check_upd = ctk.CTkCheckBox(form, text=t("check_updates_start", lang), text_color=colors["text"])
        if master.settings.data.get("check_updates", True):
            self.check_upd.select()
        self.check_upd.pack(anchor="w", padx=16, pady=(0, 14))

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=20, pady=(0, 16))
        ctk.CTkButton(
            actions, text=t("open_settings_folder", lang), fg_color=colors["panel2"], command=self._open_folder
        ).pack(side="left")
        ctk.CTkButton(
            actions, text=t("save", lang), fg_color=colors["teal"], hover_color=colors["teal_hover"], command=self._save
        ).pack(side="right")
        ctk.CTkButton(actions, text=t("cancel", lang), fg_color=colors["border"], command=self.destroy).pack(
            side="right", padx=8
        )

    def _on_appearance(self, value: str) -> None:
        lang = self.master_app.lang
        appearance = "dark" if value == t("dark", lang) else "light"
        self.master_app.apply_theme(appearance, self.master_app.settings.data.get("theme") or DEFAULT_THEME)

    def _on_theme(self, label: str) -> None:
        tid = next((k for k, v in THEME_LABELS.items() if v == label), DEFAULT_THEME)
        self.master_app.apply_theme(self.master_app.settings.data.get("appearance") or DEFAULT_APPEARANCE, tid)

    def _open_folder(self) -> None:
        path = app_dir()
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(path)  # type: ignore[attr-defined]

    def _save(self) -> None:
        lang_ui = self.master_app.lang
        appearance = "dark" if self.appearance.get() == t("dark", lang_ui) else "light"
        label = self.theme_menu.get()
        tid = next((k for k, v in THEME_LABELS.items() if v == label), DEFAULT_THEME)
        selected_lang = self.language.get()
        en_labels = {t("lang_en", "id"), t("lang_en", "en"), "English"}
        language = "en" if selected_lang in en_labels else "id"
        raw = self.ping_entry.get().replace(";", ",")
        targets = [p.strip() for p in raw.split(",") if p.strip()]
        self.master_app.settings.update(
            appearance=appearance,
            theme=tid,
            language=language,
            potato_mode=bool(self.potato.get()),
            ping_targets=targets or ["1.1.1.1", "8.8.8.8"],
            check_updates=bool(self.check_upd.get()),
            preferred_hints={"ethernet": "Tautan LAN" if language == "id" else "LAN link", "wifi": "Tautan Wi‑Fi" if language == "id" else "Wi‑Fi link"},
        )
        self.master_app.reload_ui()
        self.destroy()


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
        geo = str(self.settings.data.get("window_geometry") or "960x700")
        self.geometry(geo)
        self.minsize(860, 600)
        self.configure(fg_color=self.colors["bg"])
        self._set_window_icon()

        self.admin = is_admin()
        self.adapters: list[AdapterInfo] = []
        self.snapshot: MetricSnapshot | None = None
        self.action_log: list[str] = []
        self._health_stop = threading.Event()
        self._busy = False
        self._health_running = False

        self._build_menubar()
        self._build()
        self.after(120, self.refresh_adapters)
        self.after(400, self._start_health_loop)
        self.after(1800, self._maybe_check_updates_silent)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _set_window_icon(self) -> None:
        ico = _assets_dir() / "app_icon.ico"
        png = _assets_dir() / "app_icon.png"
        try:
            if ico.exists():
                self.iconbitmap(default=str(ico))
            elif png.exists():
                self.iconphoto(True, tk.PhotoImage(file=str(png)))
        except Exception:
            pass

    def apply_theme(self, appearance: str, theme: str) -> None:
        self.settings.data["appearance"] = appearance
        self.settings.data["theme"] = theme
        self.colors = resolve_theme(appearance, theme)
        ctk.set_appearance_mode(appearance)

    def reload_ui(self) -> None:
        self.lang = self.settings.lang()
        appearance = str(self.settings.data.get("appearance") or DEFAULT_APPEARANCE)
        theme = str(self.settings.data.get("theme") or DEFAULT_THEME)
        self.apply_theme(appearance, theme)
        for child in self.winfo_children():
            child.destroy()
        self.configure(fg_color=self.colors["bg"])
        self._build_menubar()
        self._build()
        self._log(t("settings_saved", self.lang))
        self.refresh_adapters()

    def _build_menubar(self) -> None:
        lang = self.lang
        menubar = tk.Menu(self)
        file_m = tk.Menu(menubar, tearoff=0)
        file_m.add_command(label=t("menu_refresh", lang), command=self.refresh_adapters)
        file_m.add_command(label=t("menu_revert", lang), command=self.revert)
        file_m.add_separator()
        file_m.add_command(label=t("menu_exit", lang), command=self._on_close)
        menubar.add_cascade(label=t("menu_file", lang), menu=file_m)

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
        header.pack(fill="x", padx=18, pady=(16, 8))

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
        ctk.CTkLabel(
            brand, text="Darkbinary", font=ctk.CTkFont(size=26, weight="bold"), text_color=c["text"]
        ).pack(side="left")

        admin_text = t("admin_on", lang) if self.admin else t("admin_off", lang)
        self.admin_label = ctk.CTkLabel(
            header, text=admin_text, text_color=(c["ok"] if self.admin else c["warn"])
        )
        self.admin_label.pack(side="right")

        mode = ctk.CTkFrame(self, fg_color=c["panel"], corner_radius=12)
        mode.pack(fill="x", padx=18, pady=(0, 10))
        ctk.CTkLabel(mode, text=t("mode", lang), font=ctk.CTkFont(weight="bold"), text_color=c["text"]).pack(
            side="left", padx=(12, 8), pady=10
        )
        self.mode = ctk.CTkSegmentedButton(
            mode,
            values=[t("mode_manual", lang), t("mode_auto", lang), t("mode_perapp", lang)],
            command=self._on_mode_change,
        )
        self.mode.set(t("mode_manual", lang))
        self.mode.pack(side="left", padx=(0, 12), pady=10)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self.card_a = AdapterCard(body, c, lang, on_set_primary=self.set_primary, on_rename=self.rename_adapter)
        self.card_b = AdapterCard(body, c, lang, on_set_primary=self.set_primary, on_rename=self.rename_adapter)
        self.card_a.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.card_b.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.card_a.clear()
        self.card_b.clear()

        controls = ctk.CTkFrame(self, fg_color=c["panel"], corner_radius=12)
        controls.pack(fill="x", padx=18, pady=(0, 8))
        ctk.CTkButton(
            controls, text=t("refresh", lang), width=120, fg_color=c["teal"], hover_color=c["teal_hover"], command=self.refresh_adapters
        ).pack(side="left", padx=12, pady=10)
        ctk.CTkButton(
            controls, text=t("revert", lang), width=150, fg_color=c["border"], command=self.revert
        ).pack(side="left", padx=4, pady=10)
        ctk.CTkButton(
            controls, text=t("settings", lang), width=120, fg_color=c["panel2"], command=self.open_settings
        ).pack(side="left", padx=8, pady=10)
        ctk.CTkButton(
            controls, text=t("check_update", lang), width=120, fg_color=c["teal_deep"], hover_color=c["teal_hover"], command=self.check_updates
        ).pack(side="right", padx=12, pady=10)

        self.status_var = ctk.StringVar(value=t("ready", lang))
        ctk.CTkLabel(self, textvariable=self.status_var, anchor="w", text_color=c["muted"]).pack(
            fill="x", padx=22, pady=(0, 4)
        )

        self.log_box = ctk.CTkTextbox(
            self, height=120, fg_color=c["panel"], text_color=c["text"], border_color=c["border"], border_width=1
        )
        self.log_box.pack(fill="x", padx=18, pady=(0, 16))
        self.log_box.insert("end", "Log\n")
        self.log_box.configure(state="disabled")

    def _on_mode_change(self, value: str) -> None:
        manual = t("mode_manual", self.lang)
        if value != manual:
            self.mode.set(manual)
            messagebox.showinfo(t("mode_soon_title", self.lang), t("mode_soon_body", self.lang))

    def open_settings(self) -> None:
        SettingsWindow(self)

    def open_settings_folder(self) -> None:
        path = app_dir()
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(path)  # type: ignore[attr-defined]

    def show_howto(self) -> None:
        win = ctk.CTkToplevel(self)
        win.title(t("howto_title", self.lang))
        win.geometry("560x540")
        win.transient(self)
        box = ctk.CTkTextbox(win)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        box.insert("end", t("howto_body", self.lang))
        box.configure(state="disabled")

    def show_about(self) -> None:
        repo = str(self.settings.data.get("github_repo") or DEFAULT_REPO)
        messagebox.showinfo(
            t("about_title", self.lang),
            t("about_body", self.lang, version=self.version, repo=repo),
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
        self._set_status(t("loading_adapters", self.lang))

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
            self._set_status(err)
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
                self._log(f"snapshot warn: {exc}")

        hints = self.settings.data.get("preferred_hints") or {}
        for card in (self.card_a, self.card_b):
            card.clear()

        for i, adapter in enumerate(adapters[:2]):
            label = self.settings.get_label(
                adapter.key, adapter.suggested_label(hints, lang=self.lang)
            )
            (self.card_a, self.card_b)[i].bind_adapter(adapter, label)

        count = len(adapters)
        if count == 0:
            self._set_status(t("links_none", self.lang))
        else:
            self._set_status(t("links_detected", self.lang, count=count))
        self._log(f"Refresh: {count}")

    def rename_adapter(self, adapter: AdapterInfo, label: str) -> None:
        clean = label.strip() or adapter.suggested_label(
            self.settings.data.get("preferred_hints") or {}, lang=self.lang
        )
        self.settings.set_label(adapter.key, clean)
        self._log(f"{adapter.alias} → {clean}")
        self._set_status(t("label_saved", self.lang, label=clean))
        # refresh card badge for provider match
        for card in (self.card_a, self.card_b):
            if card.adapter and card.adapter.key == adapter.key:
                card.bind_adapter(adapter, clean)

    def set_primary(self, adapter: AdapterInfo) -> None:
        if not self.admin:
            messagebox.showwarning(t("need_admin_title", self.lang), t("need_admin_body", self.lang))
            return
        if self._busy:
            return

        label = self.settings.get_label(
            adapter.key, adapter.suggested_label(self.settings.data.get("preferred_hints") or {}, lang=self.lang)
        )
        ok = messagebox.askyesno(
            t("confirm_primary_title", self.lang),
            t("confirm_primary_body", self.lang, label=label, alias=adapter.alias, ip=adapter.ipv4),
        )
        if not ok:
            return

        self._busy = True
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
            messagebox.showerror("Error", err)
            return
        self._set_status(label)
        self.refresh_adapters()

    def revert(self) -> None:
        if not self.admin:
            messagebox.showwarning(t("need_admin_title", self.lang), t("need_admin_body", self.lang))
            return
        if not self.snapshot or not self.snapshot.metrics:
            messagebox.showinfo(t("revert_title", self.lang), t("no_snapshot", self.lang))
            return
        if self._busy:
            return
        if not messagebox.askyesno(t("revert_title", self.lang), t("revert_body", self.lang)):
            return

        self._busy = True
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
            messagebox.showerror("Error", err)
            return
        self.refresh_adapters()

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

    def _check_updates_done(
        self,
        remote: Optional[str],
        url: str,
        error: Optional[str],
        setup_url: str = "",
        zip_url: str = "",
    ) -> None:
        if error and remote is None:
            if error == "NO_RELEASE":
                messagebox.showinfo("Update", f"v{self.version}")
            else:
                messagebox.showwarning("Update", error)
                if messagebox.askyesno("Update", url):
                    webbrowser.open(url)
            return

        remote = remote or ""
        if remote and version_tuple(remote) > version_tuple(self.version):
            if messagebox.askyesno("Update", f"{self.version} → {remote}"):
                asset = setup_url or zip_url
                if not asset:
                    webbrowser.open(url)
                    return
                threading.Thread(
                    target=self._download_update_worker,
                    args=(asset, bool(setup_url), remote),
                    daemon=True,
                ).start()
            elif messagebox.askyesno("Update", url):
                webbrowser.open(url)
        else:
            messagebox.showinfo("Update", f"Darkbinary v{self.version}")

    def _download_update_worker(self, url: str, is_setup: bool, remote: str) -> None:
        try:
            def prog(pct: int) -> None:
                self.after(0, lambda: self._set_status(f"{pct}%"))

            dest = download_asset(url, remote=remote, progress=prog)
            self.after(0, self._download_update_done, dest, is_setup, None)
        except Exception as e:  # noqa: BLE001
            self.after(0, self._download_update_done, None, is_setup, str(e))

    def _download_update_done(self, path: Optional[Path], is_setup: bool, error: Optional[str]) -> None:
        if error or path is None:
            messagebox.showerror("Update", error or "fail")
            return
        if is_setup or path.suffix.lower() == ".exe":
            if messagebox.askyesno("Update", str(path)):
                subprocess.Popen([str(path)], shell=True)
        else:
            messagebox.showinfo("Update", str(path))
            webbrowser.open(path.parent.as_uri())

    def _maybe_check_updates_silent(self) -> None:
        if not self.settings.data.get("check_updates", True):
            return

        def work() -> None:
            repo = str(self.settings.data.get("github_repo") or DEFAULT_REPO)
            try:
                data = fetch_latest(repo)
                tag, _html, _s, _z = pick_assets(data)
                if tag and version_tuple(tag) > version_tuple(self.version):
                    self.after(0, lambda: self._set_status(f"v{tag}"))
            except Exception:
                return

        threading.Thread(target=work, daemon=True).start()

    def _start_health_loop(self) -> None:
        def loop() -> None:
            while not self._health_stop.is_set():
                if self._health_running:
                    self._health_stop.wait(1.0)
                    continue
                adapters = list(self.adapters)[:2]
                if not adapters:
                    self._health_stop.wait(self.settings.health_interval())
                    continue
                self._health_running = True
                # Jangan flash "mengecek" tiap siklus kalau sudah ada hasil
                self.after(0, lambda: self._mark_health_loading(adapters, soft=True))
                try:
                    payload = [(a.interface_index, a.ipv4) for a in adapters]
                    results = check_many(payload, self.settings.ping_targets())
                    self.after(0, lambda r=results: self._apply_health(r))
                finally:
                    self._health_running = False
                self._health_stop.wait(self.settings.health_interval())

        threading.Thread(target=loop, daemon=True).start()

    def _mark_health_loading(self, adapters: list[AdapterInfo], soft: bool = True) -> None:
        mapping = {a.interface_index for a in adapters}
        for card in (self.card_a, self.card_b):
            if card.adapter and card.adapter.interface_index in mapping:
                if soft and card._last_health is not None:
                    continue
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
