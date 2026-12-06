"""تب «آمار»."""
import customtkinter as ctk

import db
import stats
from charts import Chart
from constants import MOODS, STAT_RANGES, WEEK
from theme import ACCENT, FONT, FONT_B, FONT_S, LINE, MUTED, RED, SURFACE, TEXT, font
from utils import fa, fmt_dur_fa, to_int, today
from widgets import card, page_title
from .base import BaseTab


class StatsTab(BaseTab):
    NAME = "مرور شب و هفته"

    def pal(self):
        """رنگ‌های حالت فعلی (روشن/تیره) برای نمودارها."""
        i = 0 if ctk.get_appearance_mode() == "Light" else 1
        return {"card": SURFACE[i], "line": LINE[i], "muted": MUTED[i], "text": TEXT[i],
                "accent": ACCENT[i], "warn": RED[i]}

    def build(self, tab):
        page_title(tab, "مرور شب و هفته", "یادداشت امروز و آمار هفته یا ماه")

        # ----- یادداشت مرور شب (ذخیره خودکار روی همان روز) -----
        self._note_job = None
        self._note_date = None
        nc = card(tab)
        nc.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(nc, text="یادداشت امروز", font=FONT_B, anchor="e").pack(fill="x", padx=18, pady=(14, 4))
        self.note = ctk.CTkEntry(nc, font=FONT, justify="right", height=40, placeholder_text="یک خط درباره امروز")
        self.note.pack(fill="x", padx=18, pady=4)
        self.note.bind("<KeyRelease>", self.on_note_key)
        self.note.bind("<FocusOut>", lambda e: self.save_note())
        self.lbl_saved = ctk.CTkLabel(nc, text="ذخیره خودکار", font=FONT_S, text_color=MUTED, anchor="w")
        self.lbl_saved.pack(fill="x", padx=18, pady=(0, 12))

        top = ctk.CTkFrame(tab, fg_color="transparent")
        top.pack(fill="x", pady=(0, 2))
        self.stat_range = ctk.CTkSegmentedButton(top, values=list(STAT_RANGES), font=FONT,
                                                 command=self.on_stat_range, height=34)
        saved = db.get_setting("stats_range", "۷ روز")
        self.stat_range.set(saved if saved in STAT_RANGES else "۷ روز")
        self.stat_range.pack(side="right")

        body = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        body.pack(fill="both", expand=True, pady=4)

        cards = ctk.CTkFrame(body, fg_color="transparent")
        cards.pack(fill="x")
        cards.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="sc")
        self.stat_vals = {}
        # ستون‌ها از چپ به راست؛ مطالعه سمت راست (اولین چیزی که در خواندن راست‌به‌چپ دیده می‌شود)
        for col, (key, title) in enumerate([("cal", "میانگین کالری"), ("mood", "میانگین مود"),
                                            ("sat", "میانگین رضایت"), ("study", "میانگین مطالعه")]):
            c = card(cards)
            c.grid(row=0, column=col, sticky="nsew", padx=4, pady=4)
            ctk.CTkLabel(c, text=title, font=FONT_S, text_color=MUTED).pack(pady=(12, 0))
            v = ctk.CTkLabel(c, text="—", font=font(18, True))
            v.pack(pady=(0, 12))
            self.stat_vals[key] = v

        grid = ctk.CTkFrame(body, fg_color="transparent")
        grid.pack(fill="x")
        grid.grid_columnconfigure((0, 1), weight=1, uniform="ch")
        self.stat_charts = {}
        for key, title, kind, row, col in [("study", "ساعت مطالعه", "bar", 0, 1),
                                           ("sat", "رضایت از روز", "line", 0, 0),
                                           ("mood", "مود", "line", 1, 1),
                                           ("cal", "کالری", "bar", 1, 0)]:
            cd = card(grid)
            cd.grid(row=row, column=col, sticky="nsew", padx=4, pady=4)
            ctk.CTkLabel(cd, text=title, font=FONT, text_color=MUTED, anchor="e").pack(fill="x", padx=14, pady=(10, 0))
            ch = Chart(cd, kind=kind, height=150, palette=self.pal)
            ch.pack(fill="x", padx=10, pady=(2, 10))
            self.stat_charts[key] = ch

        rep_card = card(body)
        rep_card.pack(fill="x", padx=4, pady=4)
        ctk.CTkLabel(rep_card, text="گزارش", font=FONT_B, anchor="e").pack(fill="x", padx=16, pady=(12, 2))
        self.stat_report = ctk.CTkLabel(rep_card, text="", font=FONT, justify="right", anchor="e", wraplength=760)
        self.stat_report.pack(fill="x", padx=16, pady=(0, 14))

    # ---------- یادداشت ----------
    def on_note_key(self, _e=None):
        if self._note_job:
            self.app.after_cancel(self._note_job)
        self.lbl_saved.configure(text="…")
        self._note_job = self.app.after(400, self.save_note)

    def save_note(self):
        self._note_job = None
        db.day_set(self._note_date or today(), note=self.note.get().strip())
        self.lbl_saved.configure(text="✓ ذخیره شد")

    def load_note(self):
        if self._note_date != today():
            self._note_date = today()
            row = db.day_get(today())
            self.note.delete(0, "end")
            self.note.insert(0, row["note"] if row and row["note"] else "")
            self.lbl_saved.configure(text="ذخیره خودکار")

    def on_close(self):
        if self._note_job:
            self.app.after_cancel(self._note_job)
            self.save_note()

    def on_stat_range(self, value):
        db.set_setting("stats_range", value)
        self.refresh()

    def refresh(self):
        if self.app.tabs.get() != self.NAME:      # فقط وقتی تب دیده می‌شود رسم می‌کنیم
            return
        self.load_note()
        n = STAT_RANGES.get(self.stat_range.get(), 7)
        goal = to_int(db.get_setting("goal", "2000"), 2000) or 2000
        days = stats.collect(n, today(), MOODS)
        s = stats.summary(days, goal, stats.study_streak(today()))

        self.stat_vals["study"].configure(text=fmt_dur_fa(s["study_avg"]))
        self.stat_vals["sat"].configure(text="—" if s["sat_avg"] is None else fa(f"{s['sat_avg']:.1f}"))
        self.stat_vals["mood"].configure(text="—" if s["mood_avg"] is None else fa(f"{s['mood_avg']:.1f}"))
        self.stat_vals["cal"].configure(text="—" if s["cal_avg"] is None else fa(int(round(s["cal_avg"]))))

        labels = [(WEEK[d["weekday"]][:1] if n <= 10 else "", str(d["day"])) for d in days]
        hover = [f"{d['month']}/{d['day']}" for d in days]
        ch = self.stat_charts
        ch["study"].set_data(labels, [d["study"] / 3600 for d in days], hover, vmin=0, fmt=lambda v: f"{v:.1f}")
        ch["sat"].set_data(labels, [d["sat"] for d in days], hover, vmin=1, vmax=10, ticks=[1, 5, 10],
                           fmt=lambda v: f"{v:g}")
        ch["mood"].set_data(labels, [d["mood"] for d in days], hover, vmin=1, vmax=5, ticks=[1, 3, 5],
                            fmt=lambda v: f"{v:g}")
        ch["cal"].set_data(labels, [d["cal"] for d in days], hover, vmin=0, goal=goal, fmt=lambda v: f"{int(v)}")
        self.stat_report.configure(text="\n".join(fa(x) for x in stats.report_lines(s, goal, fmt_dur_fa, WEEK)))

    def on_theme_change(self):
        self.refresh()
