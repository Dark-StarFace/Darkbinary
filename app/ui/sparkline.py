from __future__ import annotations

from collections import deque

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont


class Sparkline(ctk.CTkFrame):
    """Grafik latency (ms) dengan skala + warna tren.

    Latency turun (lebih baik) = hijau; naik (lebih buruk) = merah.
    """

    _GREEN = "#22C55E"
    _RED = "#EF4444"
    _MUTED = "#94A3B8"
    _GRID = "#334155"

    def __init__(
        self,
        master,
        *,
        width: int = 320,
        height: int = 72,
        color: str = "#0EA5E9",
        bg: str | None = None,
        unit: str = "ms",
        title: str = "Latency",
        **kwargs,
    ) -> None:
        fg = bg or "#111827"
        super().__init__(master, fg_color=fg, height=height + 8, **kwargs)
        self.pack_propagate(False)
        self._accent = color
        self._bg = fg
        self._unit = unit
        self._title = title
        self._values: deque[float] = deque(maxlen=40)
        self._plot_w = max(160, int(width))
        self._plot_h = max(56, int(height))
        self._img: ctk.CTkImage | None = None
        self._label = ctk.CTkLabel(self, text="", fg_color="transparent")
        self._label.pack(fill="both", expand=True, padx=4, pady=4)
        self.redraw()

    def set_color(self, color: str) -> None:
        self._accent = color

    def set_bg(self, bg: str) -> None:
        self._bg = bg
        try:
            self.configure(fg_color=bg)
        except Exception:
            pass
        self.redraw()

    def push(self, value: float | None) -> None:
        if value is None:
            return
        self._values.append(float(value))
        self.redraw()

    def _font(self, size: int = 11) -> ImageFont.ImageFont:
        for name in ("segoeui.ttf", "arial.ttf", "calibri.ttf"):
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                continue
        return ImageFont.load_default()

    def redraw(self) -> None:
        w, h = self._plot_w, self._plot_h
        img = Image.new("RGB", (w, h), self._hex_to_rgb(self._bg))
        draw = ImageDraw.Draw(img)
        font = self._font(11)
        font_sm = self._font(10)

        # Layout: left axis gutter, plot area, right latest value
        left = 36
        right = 52
        top = 16
        bottom = 8
        plot_x0, plot_y0 = left, top
        plot_x1, plot_y1 = w - right, h - bottom
        plot_w = max(10, plot_x1 - plot_x0)
        plot_h = max(10, plot_y1 - plot_y0)

        # Title
        draw.text((left, 2), f"{self._title} ({self._unit})", fill=self._hex_to_rgb(self._MUTED), font=font_sm)

        if len(self._values) < 1:
            draw.text((left, h // 2 - 6), "Menunggu data…", fill=self._hex_to_rgb(self._MUTED), font=font)
            self._img = ctk.CTkImage(light_image=img, dark_image=img, size=(w, h))
            self._label.configure(image=self._img)
            return

        vals = list(self._values)
        vmin = min(vals)
        vmax = max(vals)
        # Sedikit padding skala agar garis tidak nempel tepi
        if vmax <= vmin:
            vmax = vmin + 1.0
            vmin = max(0.0, vmin - 1.0)
        pad = max(1.0, (vmax - vmin) * 0.08)
        y_min = max(0.0, vmin - pad)
        y_max = vmax + pad
        span = y_max - y_min

        # Grid + skala Y
        for frac, raw in ((0.0, y_max), (0.5, (y_max + y_min) / 2), (1.0, y_min)):
            y = plot_y0 + frac * plot_h
            draw.line([(plot_x0, y), (plot_x1, y)], fill=self._hex_to_rgb(self._GRID), width=1)
            label = f"{raw:.0f}"
            draw.text((4, y - 6), label, fill=self._hex_to_rgb(self._MUTED), font=font_sm)

        def xy(i: int, v: float) -> tuple[float, float]:
            n = max(1, len(vals) - 1)
            x = plot_x0 + (i / n) * plot_w
            y = plot_y1 - ((v - y_min) / span) * plot_h
            return x, y

        # Segmen berwarna: turun=hijau (lebih baik), naik=merah (lebih buruk)
        if len(vals) >= 2:
            for i in range(1, len(vals)):
                x0, y0 = xy(i - 1, vals[i - 1])
                x1, y1 = xy(i, vals[i])
                if vals[i] < vals[i - 1]:
                    color = self._GREEN
                elif vals[i] > vals[i - 1]:
                    color = self._RED
                else:
                    color = self._accent
                draw.line([(x0, y0), (x1, y1)], fill=self._hex_to_rgb(color), width=2)

            # Titik terakhir
            lx, ly = xy(len(vals) - 1, vals[-1])
            last_color = self._GREEN if vals[-1] <= vals[-2] else self._RED
            r = 3
            draw.ellipse((lx - r, ly - r, lx + r, ly + r), fill=self._hex_to_rgb(last_color))
        else:
            x, y = xy(0, vals[0])
            draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill=self._hex_to_rgb(self._accent))

        # Nilai terkini di kanan
        latest = vals[-1]
        draw.text((plot_x1 + 6, plot_y0), f"{latest:.0f}", fill=self._hex_to_rgb(self._accent), font=font)
        draw.text((plot_x1 + 6, plot_y0 + 14), self._unit, fill=self._hex_to_rgb(self._MUTED), font=font_sm)

        self._img = ctk.CTkImage(light_image=img, dark_image=img, size=(w, h))
        self._label.configure(image=self._img)

    @staticmethod
    def _hex_to_rgb(value: str) -> tuple[int, int, int]:
        h = value.lstrip("#")
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        try:
            return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        except ValueError:
            return 17, 24, 39
