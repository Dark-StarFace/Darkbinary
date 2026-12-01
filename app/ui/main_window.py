from __future__ import annotations

import threading
import tkinter.messagebox as messagebox
from datetime import datetime
from typing import Callable

import customtkinter as ctk

from app.net.adapters import AdapterInfo, discover_adapters
from app.net.health import HealthResult, check_adapter_health
from app.net.privilege import is_admin
from app.net.routes import MetricSnapshot, apply_primary, capture_metrics, restore_metrics
from app.storage.settings import SettingsStore

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


STATUS_COLOR = {
    "Baik": "#1f9d55",
    "Lemah": "#d97706",
    "Mati": "#dc2626",
    "…": "#6b7280",
}


class AdapterCard(ctk.CTkFrame):
    def __init__(
        self,
        master,
        on_set_primary: Callable[[AdapterInfo], None],
        on_rename: Callable[[AdapterInfo, str], None],
        **kwargs,
    ) -> None:
        super().__init__(master, corner_radius=12, **kwargs)
        self.adapter: AdapterInfo | None = None
        self.on_set_primary = on_set_primary
        self.on_rename = on_rename

        self.label_var = ctk.StringVar(value="—")
        self.meta_var = ctk.StringVar(value="Belum ada data adapter")
        self.health_var = ctk.StringVar(value="Health: …")
        self.metric_var = ctk.StringVar(value="Metric: —")

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(14, 6))

        self.title = ctk.CTkEntry(top, textvariable=self.label_var, font=ctk.CTkFont(size=18, weight="bold"))
        self.title.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(top, text="Simpan label", width=110, command=self._save_label).pack(side="right")

        ctk.CTkLabel(self, textvariable=self.meta_var, justify="left", anchor="w").pack(
            fill="x", padx=14, pady=(0, 4)
        )
        self.health_label = ctk.CTkLabel(
            self, textvariable=self.health_var, justify="left", anchor="w", font=ctk.CTkFont(size=14, weight="bold")
        )
        self.health_label.pack(fill="x", padx=14, pady=(0, 2))
        ctk.CTkLabel(self, textvariable=self.metric_var, justify="left", anchor="w").pack(
            fill="x", padx=14, pady=(0, 10)
        )

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=14, pady=(0, 14))
        self.primary_btn = ctk.CTkButton(
            actions, text="Pakai ini sebagai utama", command=self._set_primary
        )
        self.primary_btn.pack(side="left")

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
        self.health_label.configure(text_color=STATUS_COLOR["…"])
        self.primary_btn.configure(state="disabled")

    def set_health(self, result: HealthResult | None, loading: bool = False) -> None:
        if loading:
            self.health_var.set("Health: mengecek…")
            self.health_label.configure(text_color=STATUS_COLOR["…"])
            return
        if result is None:
            self.health_var.set("Health: —")
            self.health_label.configure(text_color=STATUS_COLOR["…"])
            return
        lat = f"{result.latency_ms:.0f} ms" if result.latency_ms is not None else "—"
        jit = f"{result.jitter_ms:.0f} ms" if result.jitter_ms is not None else "—"
        self.health_var.set(
            f"Health: {result.status}  ·  latency {lat}  ·  jitter {jit}  ·  loss {result.loss_pct:.0f}%"
        )
        self.health_label.configure(text_color=STATUS_COLOR.get(result.status, STATUS_COLOR["…"]))


class DualLinkApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Dual Link")
        self.geometry("920x640")
        self.minsize(820, 560)

        self.settings = SettingsStore()
        self.admin = is_admin()
        self.adapters: list[AdapterInfo] = []
        self.snapshot: MetricSnapshot | None = None
        self.action_log: list[str] = []
        self._health_stop = threading.Event()
        self._busy = False

        self._build()
        self.after(100, self.refresh_adapters)
        self.after(400, self._start_health_loop)

    def _build(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=18, pady=(16, 8))

        ctk.CTkLabel(header, text="Dual Link", font=ctk.CTkFont(size=26, weight="bold")).pack(side="left")
        admin_text = "Admin: ya" if self.admin else "Admin: tidak — ubah route butuh Run as Administrator"
        self.admin_label = ctk.CTkLabel(header, text=admin_text, text_color=("#1f9d55" if self.admin else "#d97706"))
        self.admin_label.pack(side="right")

        mode = ctk.CTkFrame(self)
        mode.pack(fill="x", padx=18, pady=(0, 10))
        ctk.CTkLabel(mode, text="Mode:", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=(12, 8), pady=10)
        self.mode = ctk.CTkSegmentedButton(
            mode,
            values=["Manual", "Otomatis (fase berikutnya)", "Per-app (fase berikutnya)"],
        )
        self.mode.set("Manual")
        self.mode.pack(side="left", padx=(0, 12), pady=10)
        # Disable future modes by intercepting clicks via state simulation
        self.mode.configure(command=self._on_mode_change)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self.card_a = AdapterCard(body, on_set_primary=self.set_primary, on_rename=self.rename_adapter)
        self.card_b = AdapterCard(body, on_set_primary=self.set_primary, on_rename=self.rename_adapter)
        self.card_a.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.card_b.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.card_a.clear()
        self.card_b.clear()

        controls = ctk.CTkFrame(self)
        controls.pack(fill="x", padx=18, pady=(0, 8))
        ctk.CTkButton(controls, text="Refresh", width=120, command=self.refresh_adapters).pack(
            side="left", padx=12, pady=10
        )
        ctk.CTkButton(controls, text="Pulihkan default", width=150, fg_color="#6b7280", command=self.revert).pack(
            side="left", padx=4, pady=10
        )
        self.potato = ctk.CTkCheckBox(controls, text="Potato Mode (ping jarang)", command=self._toggle_potato)
        self.potato.pack(side="left", padx=16)
        if self.settings.data.get("potato_mode"):
            self.potato.select()

        self.status_var = ctk.StringVar(value="Siap.")
        ctk.CTkLabel(self, textvariable=self.status_var, anchor="w").pack(fill="x", padx=22, pady=(0, 4))

        self.log_box = ctk.CTkTextbox(self, height=120)
        self.log_box.pack(fill="x", padx=18, pady=(0, 16))
        self.log_box.insert("end", "Log aksi akan muncul di sini.\n")
        self.log_box.configure(state="disabled")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_mode_change(self, value: str) -> None:
        if value != "Manual":
            self.mode.set("Manual")
            messagebox.showinfo(
                "Belum tersedia",
                "Mode Otomatis dan Per-app dijadwalkan di fase berikutnya.\nMVP sekarang: Manual + monitor.",
            )

    def _toggle_potato(self) -> None:
        self.settings.data["potato_mode"] = bool(self.potato.get())
        self.settings.save()
        self._log(f"Potato Mode = {self.settings.data['potato_mode']}")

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
            except Exception as exc:  # noqa: BLE001 — tampilkan di UI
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
                    f"Snapshot metric disimpan ({self.snapshot.captured_at}): "
                    + ", ".join(f"{i}={m}" for i, m in self.snapshot.metrics.items())
                )
            except Exception as exc:  # noqa: BLE001
                self._log(f"Peringatan: gagal snapshot metric ({exc})")

        hints = self.settings.data.get("preferred_hints") or {}
        cards = [self.card_a, self.card_b]
        for card in cards:
            card.clear()

        for i, adapter in enumerate(adapters[:2]):
            label = self.settings.get_label(adapter.key, adapter.suggested_label(hints))
            cards[i].bind_adapter(adapter, label)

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
                "Tutup app, klik kanan 'Buka Dual Link.bat' → Run as administrator.",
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
            messagebox.showwarning(
                "Butuh Administrator",
                "Pulihkan default butuh Run as Administrator.",
            )
            return
        if not self.snapshot or not self.snapshot.metrics:
            messagebox.showinfo("Tidak ada snapshot", "Belum ada snapshot metric dari saat app start.")
            return
        if self._busy:
            return
        ok = messagebox.askyesno(
            "Pulihkan default",
            "Kembalikan InterfaceMetric seperti snapshot saat Dual Link start?",
        )
        if not ok:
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
                            results[adapter.interface_index] = HealthResult(
                                None, None, 100.0, "Mati", str(exc)
                            )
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
        self._health_stop.set()
        self.destroy()
