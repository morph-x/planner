"""Small Canvas-based charts used by the statistics tab."""
import tkinter as tk

import customtkinter as ctk

from theme import FAMILY


class Chart(ctk.CTkFrame):
    def __init__(self, master, kind, height, palette):
        super().__init__(master, fg_color="transparent", height=height)
        self.pack_propagate(False)
        self.kind = kind
        self.palette = palette
        self.labels = []
        self.values = []
        self.hover = []
        self.vmin = None
        self.vmax = None
        self.goal = None
        self.ticks = None
        self.format_value = str
        self.canvas = tk.Canvas(self, height=height, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _event: self._render_chart())
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", lambda _event: self.canvas.delete("tooltip"))

    def set_data(self, labels, values, hover, vmin=None, vmax=None, goal=None,
                 ticks=None, fmt=str):
        if len(labels) != len(values) or len(values) != len(hover):
            raise ValueError("labels, values, and hover must have the same length")
        self.labels = list(labels)
        self.values = list(values)
        self.hover = list(hover)
        self.vmin = vmin
        self.vmax = vmax
        self.goal = goal
        self.ticks = ticks
        self.format_value = fmt
        self._render_chart()

    def _render_chart(self):
        canvas = self.canvas
        canvas.delete("all")
        colors = self.palette()
        canvas.configure(bg=colors["card"])
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width < 40 or height < 40 or not self.values:
            return

        left, right, top, bottom = 34, width - 12, 12, height - 25
        if right <= left or bottom <= top:
            return
        values = [float(value) if value is not None else None for value in self.values]
        present = [value for value in values if value is not None]
        low = self.vmin if self.vmin is not None else (min(present) if present else 0)
        high = self.vmax if self.vmax is not None else (max(present) if present else 1)
        if self.goal is not None:
            high = max(high, self.goal)
        if high <= low:
            high = low + 1

        tick_values = self.ticks or [low, (low + high) / 2, high]
        for tick in tick_values:
            y = bottom - (tick - low) / (high - low) * (bottom - top)
            canvas.create_line(left, y, right, y, fill=colors["line"])
            canvas.create_text(left - 5, y, text=self.format_value(tick), anchor="e",
                               fill=colors["muted"], font=(FAMILY, 9))

        if self.goal is not None and low <= self.goal <= high:
            y = bottom - (self.goal - low) / (high - low) * (bottom - top)
            canvas.create_line(left, y, right, y, fill=colors["warn"], dash=(3, 3))

        count = len(values)
        x_positions = [
            left + (right - left) * index / max(count - 1, 1)
            for index in range(count)
        ]
        points = []
        for x, value in zip(x_positions, values):
            if value is None:
                points.append(None)
                continue
            y = bottom - (value - low) / (high - low) * (bottom - top)
            points.append((x, y))

        if self.kind == "bar":
            slot = (right - left) / max(count, 1)
            bar_width = min(18, slot * 0.62)
            for point in points:
                if point is None:
                    continue
                x, y = point
                canvas.create_rectangle(x - bar_width / 2, y, x + bar_width / 2, bottom,
                                        fill=colors["accent"], outline="")
        else:
            previous = None
            for point in points:
                if point is None:
                    previous = None
                    continue
                x, y = point
                if previous is not None:
                    canvas.create_line(*previous, x, y, fill=colors["accent"], width=2)
                canvas.create_oval(x - 3, y - 3, x + 3, y + 3,
                                   fill=colors["accent"], outline="")
                previous = point

        for index, (x, label) in enumerate(zip(x_positions, self.labels)):
            if label:
                anchor = "w" if index == 0 else ("e" if index == count - 1 else "center")
                canvas.create_text(x, height - 10, text=label, anchor=anchor,
                                   fill=colors["muted"], font=(FAMILY, 9))

    def _on_motion(self, event):
        if not self.values:
            return
        width = self.canvas.winfo_width()
        left, right = 34, width - 12
        if right <= left:
            return
        position = round((event.x - left) * max(len(self.values) - 1, 0) / (right - left))
        if not 0 <= position < len(self.values):
            self.canvas.delete("tooltip")
            return
        value = self.values[position]
        text = self.hover[position]
        if value is not None:
            text = f"{text}: {self.format_value(value)}"
        self.canvas.delete("tooltip")
        self.canvas.create_text(
            min(max(event.x, 55), width - 55), 8, text=text, anchor="n",
            fill=self.palette()["text"], font=(FAMILY, 10), tags="tooltip",
        )
