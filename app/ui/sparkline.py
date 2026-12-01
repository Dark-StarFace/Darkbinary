from __future__ import annotations

import tkinter as tk
from collections import deque


class Sparkline(tk.Canvas):
    """Mini grafik latency (ms) — makin rendah makin bagus."""

    def __init__(self, master, *, width: int = 220, height: int = 36, color: str = "#0EA5E9", **kwargs):
        super().__init__(
            master,
            width=width,
            height=height,
            bg=kwargs.pop("bg", "#111827"),
            highlightthickness=0,
            **kwargs,
        )
        self._color = color
        self._values: deque[float] = deque(maxlen=40)
        self._w = width
        self._h = height

    def set_color(self, color: str) -> None:
        self._color = color

    def push(self, value: float | None) -> None:
        if value is None:
            return
        self._values.append(float(value))
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        if len(self._values) < 2:
            return
        vals = list(self._values)
        vmin = min(vals)
        vmax = max(vals)
        span = max(1.0, vmax - vmin)
        n = len(vals)
        pts: list[float] = []
        for i, v in enumerate(vals):
            x = i * (self._w - 4) / (n - 1) + 2
            y = self._h - 4 - ((v - vmin) / span) * (self._h - 8)
            pts.extend([x, y])
        self.create_line(*pts, fill=self._color, width=2, smooth=True)
