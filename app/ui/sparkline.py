from __future__ import annotations

from collections import deque

import customtkinter as ctk
from PIL import Image, ImageDraw


class Sparkline(ctk.CTkFrame):
    """Mini grafik latency via PIL + CTkLabel.

    Penting: jangan pakai atribut ``_w`` / ``_h`` — itu reserved Tkinter
    (path widget). Makanya error ``bad argument "280": must be name of window``.
    """

    def __init__(
        self,
        master,
        *,
        width: int = 220,
        height: int = 36,
        color: str = "#0EA5E9",
        bg: str | None = None,
        **kwargs,
    ) -> None:
        fg = bg or "#111827"
        super().__init__(master, fg_color=fg, height=height + 8, **kwargs)
        self.pack_propagate(False)
        self._color = color
        self._bg = fg
        self._values: deque[float] = deque(maxlen=40)
        self._plot_w = max(40, int(width))
        self._plot_h = max(20, int(height))
        self._img: ctk.CTkImage | None = None
        self._label = ctk.CTkLabel(self, text="", fg_color="transparent")
        self._label.pack(fill="both", expand=True, padx=4, pady=4)
        self.redraw()

    def set_color(self, color: str) -> None:
        self._color = color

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

    def redraw(self) -> None:
        img = Image.new("RGB", (self._plot_w, self._plot_h), self._hex_to_rgb(self._bg))
        draw = ImageDraw.Draw(img)
        if len(self._values) >= 2:
            vals = list(self._values)
            vmin = min(vals)
            vmax = max(vals)
            span = max(1.0, vmax - vmin)
            n = len(vals)
            pts: list[tuple[float, float]] = []
            for i, v in enumerate(vals):
                x = i * (self._plot_w - 4) / (n - 1) + 2
                y = self._plot_h - 4 - ((v - vmin) / span) * (self._plot_h - 8)
                pts.append((x, y))
            draw.line(pts, fill=self._hex_to_rgb(self._color), width=2)
        self._img = ctk.CTkImage(light_image=img, dark_image=img, size=(self._plot_w, self._plot_h))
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
