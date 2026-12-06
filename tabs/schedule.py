"""تب «برنامه هفتگی»: کلاس‌ها و ساعت‌های کاری، با بررسی ساعت‌ها."""
import customtkinter as ctk

import db
from constants import KINDS, WEEK
from theme import ACCENT, ACCENT_H, ACCENT_L, CARD, FONT, FONT_B, FONT_S, MUTED, ON_ACCENT, RED, font
from utils import clear, fa, parse_time, today_wd
from widgets import card, day_chip, delete_with_undo, page_title
from .base import BaseTab


class ScheduleTab(BaseTab):
    NAME = "تقویم و برنامه ماه"

    def build(self, tab):
        page_title(tab, "تقویم و برنامه ماه", "کلاس‌ها و ساعت‌های کاری هفته را یک‌بار وارد کن؛ هر هفته تکرار می‌شه")
        form = card(tab)
        form.pack(fill="x", pady=(0, 10))
        r1 = ctk.CTkFrame(form, fg_color="transparent")
        r1.pack(fill="x", padx=14, pady=(14, 2))
        self.s_kind = ctk.CTkOptionMenu(r1, values=KINDS, font=FONT, width=110)
        self.s_kind.pack(side="right", padx=3)
        self.s_title = ctk.CTkEntry(r1, font=FONT, justify="right", placeholder_text="عنوان (درس یا محل کار)")
        self.s_title.pack(side="right", fill="x", expand=True, padx=3)
        self.s_day = ctk.CTkOptionMenu(r1, values=WEEK, font=FONT, width=110)
        self.s_day.set(WEEK[today_wd()])
        self.s_day.pack(side="right", padx=3)

        r2 = ctk.CTkFrame(form, fg_color="transparent")
        r2.pack(fill="x", padx=14, pady=(2, 14))
        ctk.CTkLabel(r2, text="از ساعت", font=FONT).pack(side="right", padx=3)
        self.s_start = ctk.CTkEntry(r2, font=FONT, width=70, placeholder_text="08:00", justify="center")
        self.s_start.pack(side="right", padx=3)
        ctk.CTkLabel(r2, text="تا", font=FONT).pack(side="right", padx=3)
        self.s_end = ctk.CTkEntry(r2, font=FONT, width=70, placeholder_text="10:00", justify="center")
        self.s_end.pack(side="right", padx=3)
        self.s_place = ctk.CTkEntry(r2, font=FONT, width=150, justify="right", placeholder_text="مکان (اختیاری)")
        self.s_place.pack(side="right", padx=8)
        ctk.CTkButton(r2, text="افزودن", font=font(13, True), width=100, height=36, fg_color=ACCENT, hover_color=ACCENT_H,
                      text_color=ON_ACCENT, border_width=0, command=self.add_sched).pack(side="left", padx=3)

        self._border = self.s_start.cget("border_color")
        for e in (self.s_title, self.s_start, self.s_end, self.s_place):
            e.bind("<Return>", self.add_sched)
        for e in (self.s_start, self.s_end):
            e.bind("<KeyRelease>", lambda ev: self.reset_borders())

        self.s_list = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        self.s_list.pack(fill="both", expand=True, pady=6)

    def reset_borders(self):
        self.s_start.configure(border_color=self._border)
        self.s_end.configure(border_color=self._border)

    def add_sched(self, _e=None):
        title = self.s_title.get().strip()
        if not title:
            self.s_title.focus()
            return
        start, end = parse_time(self.s_start.get()), parse_time(self.s_end.get())
        bad = [e for e, v in ((self.s_start, start), (self.s_end, end)) if v is None]
        if not bad and end <= start:
            bad = [self.s_start, self.s_end]
        if bad:
            for e in bad:
                e.configure(border_color=RED)
            self.app.notify("ساعت‌ها رو مثل 08:00 و 10:00 وارد کن (پایان باید بعد از شروع باشه)")
            return
        db.ex("INSERT INTO schedule(kind, title, weekday, start, end, place) VALUES(?,?,?,?,?,?)",
              (self.s_kind.get(), title, WEEK.index(self.s_day.get()), start, end, self.s_place.get().strip()))
        self.s_title.delete(0, "end")
        self.s_start.delete(0, "end")
        self.s_end.delete(0, "end")
        self.s_place.delete(0, "end")
        self.reset_borders()
        self.s_title.focus()
        self.app.notify("✓ به برنامه اضافه شد", ms=1800)
        self.refresh()

    def refresh(self):
        clear(self.s_list)
        any_row = False
        for i, name in enumerate(WEEK):
            rows = db.q("SELECT * FROM schedule WHERE weekday=? ORDER BY start", (i,))
            if not rows:
                continue
            any_row = True
            is_today = i == today_wd()
            day_chip(self.s_list, name + ("  (امروز)" if is_today else ""), is_today).pack(anchor="e", pady=(10, 4), padx=2)
            for r in rows:
                row = ctk.CTkFrame(self.s_list, fg_color=ACCENT_L, corner_radius=10)
                row.pack(fill="x", pady=2, padx=2)
                ctk.CTkLabel(row, font=FONT,
                             text=fa(f"{r['start']} تا {r['end']}  |  {r['kind']}: {r['title']} {r['place'] or ''}")
                             ).pack(side="right", padx=6, pady=3)
                ctk.CTkButton(row, text="✕", width=26, height=22, font=FONT_S, fg_color="transparent", border_width=0,
                              text_color=MUTED, hover_color=CARD,
                              command=lambda x=r["id"]: delete_with_undo(self.app, "schedule", x, "از برنامه حذف شد")
                              ).pack(side="left")
        if not any_row:
            ctk.CTkLabel(self.s_list, text="هنوز برنامه‌ای ثبت نشده؛ از فرم بالا اضافه کن", font=FONT,
                         text_color=MUTED).pack(pady=20)
