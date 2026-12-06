"""ویجت‌ها و کارهای رابط که بیش از یک تب استفاده می‌کند (کارت، نوار پیشرفت راست‌به‌چپ، ردیف کار…)."""
import customtkinter as ctk

import db
from theme import (AMBER, ACCENT, ACCENT_D, ACCENT_L, CARD, FAMILY, FONT, FONT_B, FONT_S, LINE, LINE_H, MUTED, PILL,
                   RED, SURFACE, TEXT, TRACK, font)
from utils import today


# ---------- اجزای ظاهری ماکت ----------
def card(parent, **kw):
    """کارت سفید با حاشیه نازک و گوشه گرد ۱۶ (مثل .c در ماکت)."""
    return ctk.CTkFrame(parent, fg_color=SURFACE, border_width=1, border_color=LINE, corner_radius=16, **kw)


def card_header(parent, title, small=""):
    """تیتر کارت: عنوان پررنگ سمت راست، متن کوچک خاکستری سمت چپ. برگرداندن لیبل کوچک."""
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(fill="x", padx=18, pady=(16, 8))
    ctk.CTkLabel(row, text=title, font=FONT_B).pack(side="right")
    lbl = ctk.CTkLabel(row, text=small, font=FONT_S, text_color=MUTED)
    lbl.pack(side="left")
    return lbl


def pill(parent, text, fg=PILL, color=ACCENT_D, size=11):
    return ctk.CTkLabel(parent, text=text, font=font(size), fg_color=fg, text_color=color,
                        corner_radius=10, height=20)


def sub(parent, text="", **kw):
    kw.setdefault("font", FONT_S)
    return ctk.CTkLabel(parent, text=text, text_color=MUTED, anchor="e", **kw)


class RBar(ctk.CTkFrame):
    """نوار پیشرفت راست‌به‌چپ (پر شدن از سمت راست، مثل ماکت). اگر on_pick بدهی با کلیک مقدار انتخاب می‌شود."""

    def __init__(self, master, height=8, on_pick=None, fill=ACCENT, **kw):
        cur = {"cursor": "hand2"} if on_pick else {}
        super().__init__(master, height=height, corner_radius=height // 2 + 1, fg_color=TRACK, **cur, **kw)
        self._fill = ctk.CTkFrame(self, corner_radius=height // 2 + 1, fg_color=fill, height=height, **cur)
        self._v = 0.0
        self._on_pick = on_pick
        if on_pick:
            for w in (self, self._fill):
                w.bind("<Button-1>", self._click)
                w.bind("<B1-Motion>", self._click)

    def set(self, v, color=None):
        self._v = max(0.0, min(1.0, v))
        if color is not None:
            self._fill.configure(fg_color=color)
        if self._v <= 0.005:
            self._fill.place_forget()
        else:
            self._fill.place(relx=1.0, rely=0, anchor="ne", relwidth=self._v, relheight=1)

    def _click(self, e):
        w = max(self.winfo_width(), 1)
        x = e.x_root - self.winfo_rootx()          # فاصله از لبه چپ نوار
        self._on_pick(max(0.0, min(1.0, 1 - x / w)))


# ---------- کارها ----------
def delete_with_undo(app, table, rid, label):
    """یک ردیف را حذف می‌کند و تا چند ثانیه دکمه «برگردان» نشان می‌دهد.
    اسم جدول فقط از کد خودمان می‌آید."""
    rows = db.q(f"SELECT * FROM {table} WHERE id=?", (rid,))
    if not rows:
        return
    row = dict(rows[0])
    db.ex(f"DELETE FROM {table} WHERE id=?", (rid,))

    def undo():
        cols = list(row)
        db.ex(f"INSERT INTO {table}({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
              tuple(row[c] for c in cols))
        app.refresh_current()

    app.notify(label, undo=undo)
    app.refresh_current()


def task_row(app, parent, r, on_edit=None, star=True):
    """ردیف کار مثل ماکت: تیک راست، عنوان، برچسب (کار/دانشگاه/شخصی) چپ.
    انجام‌شده = خط‌خورده و کم‌رنگ، عقب‌افتاده = حاشیه قرمز."""

    def toggle(tid):
        db.ex("UPDATE tasks SET done = 1 - done WHERE id=?", (tid,))
        app.refresh_current()

    overdue = not r["done"] and (r["date"] or "9999") < today()
    row = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=10,
                       border_width=1 if overdue else 0, border_color=RED)
    row.pack(fill="x", pady=4, padx=2)
    tid = r["id"]
    cb = ctk.CTkCheckBox(row, text="", width=18, checkbox_width=18, checkbox_height=18,
                         command=lambda i=tid: toggle(i))
    cb.pack(side="right", padx=(12, 10), pady=9)
    if r["done"]:
        cb.select()
    lbl = ctk.CTkLabel(row, text=r["title"], anchor="e",
                       font=ctk.CTkFont(family=FAMILY, size=13, overstrike=bool(r["done"])),
                       text_color=MUTED if r["done"] else TEXT)
    lbl.pack(side="right")
    lbl.bind("<Button-1>", lambda e: toggle(tid))
    keys = r.keys()
    if "tag" in keys and r["tag"]:
        pill(row, r["tag"]).pack(side="left", padx=(8, 6))
    ctk.CTkButton(row, text="✕", width=24, height=22, font=FONT_S, fg_color="transparent", border_width=0,
                  text_color=MUTED, hover_color=PILL,
                  command=lambda i=tid: delete_with_undo(app, "tasks", i, "کار حذف شد")
                  ).pack(side="left", padx=(2, 0))
    if on_edit:
        ctk.CTkButton(row, text="✎", width=24, height=22, font=FONT_S, fg_color="transparent",
                      border_width=0, text_color=MUTED, hover_color=PILL,
                      command=lambda rr=r: on_edit(rr)).pack(side="left")
    if star:
        imp = bool(r["important"])
        ctk.CTkButton(row, text="★" if imp else "☆", width=24, height=22, font=FONT_S, fg_color="transparent",
                      border_width=0, text_color=AMBER if imp else MUTED, hover_color=PILL,
                      command=lambda i=tid: (db.ex("UPDATE tasks SET important = 1 - important WHERE id=?", (i,)),
                                             app.refresh_current())).pack(side="left")


def mini_row(parent, text, on_delete):
    """یک خط ساده با متن و دکمه حذف (برای لیست غذا و جلسه‌های درس)."""
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(fill="x")
    ctk.CTkLabel(row, text=text, font=FONT).pack(side="right", padx=4)
    ctk.CTkButton(row, text="✕", width=26, height=22, font=FONT_S, fg_color="transparent", border_width=0,
                  text_color=MUTED, hover_color=PILL, command=on_delete).pack(side="left")


def day_chip(parent, text, active=False):
    """برچسب روز/وعده (شنبه، صبحانه…) در لیست‌ها."""
    return ctk.CTkLabel(parent, text=text, font=font(13, True), corner_radius=10, width=130,
                        fg_color=ACCENT if active else ACCENT_L,
                        text_color=("#FFFFFF", "#FFFFFF") if active else ACCENT_D)


def page_title(parent, text, subtitle=""):
    """تیتر بزرگ بالای هر صفحه (مثل «امروز از کجا شروع کنم؟» در ماکت)."""
    box = ctk.CTkFrame(parent, fg_color="transparent")
    box.pack(fill="x", pady=(0, 12))
    ctk.CTkLabel(box, text=text, font=font(22, True), anchor="e").pack(fill="x")
    if subtitle:
        ctk.CTkLabel(box, text=subtitle, font=FONT, text_color=MUTED, anchor="e").pack(fill="x")
    return box
