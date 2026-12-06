"""صفحه «امروز»: داشبورد ماکت (کارهای امروز، برنامه، حال و رضایت، تایمر درس، آب و غذا)."""
import datetime

import customtkinter as ctk

import db
from constants import MEALS, MOOD_SHOW, WATER_CUPS
from theme import (ACCENT, ACCENT_D, ACCENT_H, ACCENT_L, AMBER, AMBER_L, AMBER_M, CARD, FONT, FONT_S, LINE_H,
                   MUTED, ON_ACCENT, TEXT, WATER, WATER_F, WHITE, font)
from utils import clear, date_fa, fa, fmt_clock, fmt_dur_fa, parse_quick, to_int, today, today_wd
from widgets import RBar, card, card_header, pill, sub, task_row
from .base import BaseTab
from .study import StudyTab
from .tasks import TasksTab

DAY_MIN = 15 * 60          # پنجره روز برای «وقت آزاد»: ۰۷:۰۰ تا ۲۲:۰۰


class TodayTab(BaseTab):
    NAME = "امروز"

    def __init__(self, app, tab):
        self._loaded_date = None   # تاریخی که فیلدهای «حال امروز» برایش لود شده
        self._sat = None
        self._mood = ""
        super().__init__(app, tab)

    # ---------- ساخت ----------
    def build(self, tab):
        # ----- سربرگ: عنوان، تاریخ، ثبت سریع -----
        top = ctk.CTkFrame(tab, fg_color="transparent")
        top.pack(fill="x", pady=(0, 14))
        title = ctk.CTkFrame(top, fg_color="transparent")
        title.pack(side="right")
        ctk.CTkLabel(title, text="امروز از کجا شروع کنم؟", font=font(22, True), anchor="e").pack(anchor="e")
        self.lbl_date = ctk.CTkLabel(title, text="", font=FONT, text_color=MUTED, anchor="e")
        self.lbl_date.pack(anchor="e", pady=(2, 0))

        self.quick = ctk.CTkEntry(top, font=FONT, justify="right", height=44, corner_radius=12,
                                  placeholder_text="مثلاً: تا پنجشنبه فصل سه رو بخونم")
        self.quick.pack(side="right", fill="x", expand=True, padx=(32, 8))
        self.quick.bind("<Return>", self.quick_add)
        self.quick.bind("<KeyRelease>", lambda e: self.paint_quick())
        ctk.CTkButton(top, text="ثبت", font=font(13, True), width=70, height=44, corner_radius=12,
                      fg_color=ACCENT, hover_color=ACCENT_H, text_color=ON_ACCENT, border_width=0,
                      command=self.quick_add).pack(side="right", padx=(0, 8))
        self.pill_due = pill(top, "", size=12)
        self.pill_due.pack(side="right", padx=3)
        self.pill_len = pill(top, "", size=12)
        self.pill_len.pack(side="right", padx=3)

        # ----- شبکه کارت‌ها: ۳ ستون (راست: کارها)، ۲ ردیف -----
        grid = ctk.CTkFrame(top.master, fg_color="transparent")
        grid.pack(fill="both", expand=True)
        for col, w in ((0, 10), (1, 10), (2, 12)):
            grid.grid_columnconfigure(col, weight=w, uniform="dash")
        grid.grid_rowconfigure((0, 1), weight=1, uniform="dashrow")

        self.build_tasks(grid)
        self.build_schedule(grid)
        self.build_mood(grid)
        self.build_study(grid)
        self.build_water(grid)
        self.paint_quick()

    def _cell(self, grid, row, col, **kw):
        c = card(grid)
        c.grid(row=row, column=col, sticky="nsew", padx=7, pady=7, **kw)
        c.pack_propagate(False)
        return c

    # --- کارها ---
    def build_tasks(self, grid):
        c = self._cell(grid, 0, 2, rowspan=2)
        self.lbl_prog = card_header(c, "کارهای امروز")
        self.prog_bar = RBar(c, height=8)
        self.prog_bar.pack(fill="x", padx=18, pady=(0, 6))
        self.prog_bar.set(0)
        self.foot = ctk.CTkFrame(c, fg_color="transparent")
        self.foot.pack(side="bottom", fill="x", padx=18, pady=(0, 14))
        self.task_list = ctk.CTkScrollableFrame(c, fg_color="transparent")
        self.task_list.pack(fill="both", expand=True, padx=10, pady=(0, 4))

    # --- برنامه امروز ---
    def build_schedule(self, grid):
        c = self._cell(grid, 0, 1)
        self.lbl_free = card_header(c, "برنامه امروز")
        self.sched_list = ctk.CTkFrame(c, fg_color="transparent")
        self.sched_list.pack(fill="both", expand=True, padx=18, pady=(0, 12))

    # --- حال و رضایت ---
    def build_mood(self, grid):
        c = self._cell(grid, 0, 0)
        hint = card_header(c, "حال و هوا و رضایت", "مرور شب")
        hint.configure(cursor="hand2")
        hint.bind("<Button-1>", lambda e: self.app.show_tab("مرور شب و هفته"))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=15, pady=(2, 0))
        self._mood_btns = {}
        for key, label in MOOD_SHOW:           # از بد (راست) تا عالی (چپ)
            b = ctk.CTkButton(row, text=label, font=FONT, width=10, height=44, corner_radius=10,
                              command=lambda k=key: self.pick_mood(k))
            b.pack(side="right", expand=True, fill="x", padx=3)
            self._mood_btns[key] = b

        sc = ctk.CTkFrame(c, fg_color="transparent")
        sc.pack(fill="x", padx=18, pady=(18, 4))
        self.sat_num = ctk.CTkLabel(sc, text="—", font=font(28, True))
        self.sat_num.pack(side="right")
        ctk.CTkLabel(sc, text="از ۱۰ · رضایت از امروز", font=FONT_S, text_color=MUTED
                     ).pack(side="right", padx=8, pady=(8, 0))
        self.sat_bar = RBar(c, height=8, on_pick=self.pick_sat)
        self.sat_bar.pack(fill="x", padx=18, pady=(2, 0))
        self.sat_bar.set(0)
        sub(c, "برای ثبت رضایت روی نوار کلیک کن").pack(fill="x", padx=18, pady=(6, 0))

    # --- باهم درس بخونیم ---
    def build_study(self, grid):
        c = self._cell(grid, 1, 1)
        self.lbl_total = card_header(c, "باهم درس بخونیم")
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(4, 10))
        self.clock = ctk.CTkLabel(row, text=fmt_clock(25 * 60), font=font(34, True))
        self.clock.pack(side="right")
        txt = ctk.CTkFrame(row, fg_color="transparent")
        txt.pack(side="right", padx=14)
        self.lbl_subject = sub(txt, "", justify="right")
        self.lbl_subject.pack(anchor="e")
        self.lbl_subject.bind("<Button-1>", lambda e: self.app.show_tab(StudyTab.NAME))
        self.lbl_phase = sub(txt, "", justify="right")
        self.lbl_phase.pack(anchor="e")
        btns = ctk.CTkFrame(c, fg_color="transparent")
        btns.pack(fill="x", padx=18)
        ctk.CTkButton(btns, text="شروع", font=font(13, True), height=44, corner_radius=10, fg_color=ACCENT,
                      hover_color=ACCENT_H, text_color=ON_ACCENT, border_width=0,
                      command=lambda: self.study().st_start()).pack(side="right", expand=True, fill="x", padx=(4, 0))
        ctk.CTkButton(btns, text="توقف", font=FONT, height=44, corner_radius=10,
                      command=lambda: self.study().st_pause()).pack(side="right", expand=True, fill="x", padx=(0, 4))

    # --- آب و غذا ---
    def build_water(self, grid):
        c = self._cell(grid, 1, 0)
        card_header(c, "آب و غذا", "امروز")
        cups = ctk.CTkFrame(c, fg_color="transparent")
        cups.pack(fill="x", padx=18, pady=(0, 12))
        self._cups = []
        for i in range(WATER_CUPS):             # اولین لیوان سمت راست است
            cup = ctk.CTkFrame(cups, width=22, height=26, corner_radius=6, border_width=2, border_color=WATER,
                               fg_color=WHITE, cursor="hand2")
            cup.pack(side="right", padx=2)
            cup.bind("<Button-1>", lambda e, n=i: self.pick_water(n))
            self._cups.append(cup)
        meals = ctk.CTkFrame(c, fg_color="transparent")
        meals.pack(fill="x", padx=15)
        meals.grid_columnconfigure((0, 1, 2), weight=1, uniform="meal")
        self._meal_lbl = {}
        for col, name in ((2, "صبحانه"), (1, "ناهار"), (0, "شام")):
            m = ctk.CTkFrame(meals, fg_color=CARD, corner_radius=8, cursor="hand2")
            m.grid(row=0, column=col, sticky="nsew", padx=3)
            ctk.CTkLabel(m, text=name, font=FONT_S).pack(pady=(6, 0))
            v = ctk.CTkLabel(m, text="—", font=FONT_S)
            v.pack(pady=(0, 6))
            self._meal_lbl[name] = v
            for w in (m, *m.winfo_children()):
                w.bind("<Button-1>", lambda e: self.app.show_tab("رژیم و کالری"))
        self.lbl_cal = sub(c, "")
        self.lbl_cal.pack(fill="x", padx=18, pady=(10, 0))

    # ---------- کمکی ----------
    def study(self):
        return self.app.page(StudyTab.NAME)

    def on_show_study(self):
        """با هر تغییر تایمر، کارت درس به‌روز می‌شود."""
        s = self.study().snapshot()
        self.clock.configure(text=s["clock"])
        self.lbl_subject.configure(text=s["subject"] or "درس یا پروژه را انتخاب کن (کلیک)")
        phase = {"focus": "تمرکز · استراحت ۵ دقیقه", "rest": "در حال استراحت"}[s["phase"]]
        self.lbl_phase.configure(text=fa(phase))
        self.lbl_total.configure(text=f"مجموع امروز: {fmt_dur_fa(StudyTab.today_total())}")

    # ---------- ثبت سریع ----------
    def paint_quick(self):
        date, label, mins = parse_quick(self.quick.get())
        self.pill_due.configure(text=f"مهلت: {label or 'امروز'}")
        self.pill_len.configure(text=f"مدت: {fmt_dur_fa(mins * 60) if mins else '—'}")

    def quick_add(self, _e=None):
        title = self.quick.get().strip()
        if not title:
            self.quick.focus()
            return
        date, _label, mins = parse_quick(title)
        db.ex("INSERT INTO tasks(title, date, important, minutes) VALUES(?,?,?,?)",
              (title, date or today(), 0, mins))
        self.quick.delete(0, "end")
        self.paint_quick()
        self.quick.focus()
        self.app.notify("✓ کار اضافه شد" + ("" if not date or date == today() else " (برای روز مهلت)"), ms=1800)
        self.refresh()

    def show_overdue(self):
        self.app.page(TasksTab.NAME).set_filter("انجام‌نشده")
        self.app.show_tab(TasksTab.NAME)

    # ---------- حال امروز ----------
    def pick_mood(self, key):
        self._mood = "" if self._mood == key else key       # کلیک دوباره = برداشتن انتخاب
        db.day_set(self._loaded_date or today(), mood=self._mood)
        self.paint_mood()

    def pick_sat(self, frac):
        self._sat = max(1, min(10, round(frac * 10)))
        db.day_set(self._loaded_date or today(), satisfaction=self._sat)
        self.paint_sat()

    def paint_mood(self):
        for key, b in self._mood_btns.items():
            on = key == self._mood
            b.configure(fg_color=AMBER_M if on else WHITE, border_width=1, border_color=AMBER if on else LINE_H,
                        hover_color=AMBER_M if on else ACCENT_L, text_color=TEXT,
                        font=font(13, on))

    def paint_sat(self):
        self.sat_num.configure(text=fa(self._sat) if self._sat else "—")
        self.sat_bar.set((self._sat or 0) / 10)

    # ---------- آب ----------
    def water_cups(self):
        r = db.q("SELECT cups FROM water WHERE date=?", (today(),))
        return r[0]["cups"] if r else 0

    def pick_water(self, i):
        n = self.water_cups()
        new = i if n == i + 1 else i + 1        # کلیک روی آخرین لیوان پر = یکی کم کن
        db.ex("INSERT OR REPLACE INTO water(date, cups) VALUES(?,?)", (today(), new))
        self.paint_water()

    def paint_water(self):
        n = self.water_cups()
        for i, cup in enumerate(self._cups):
            cup.configure(fg_color=WATER_F if i < n else WHITE)

    # ---------- به‌روزرسانی ----------
    def refresh(self):
        self.lbl_date.configure(text=date_fa())
        if self.on_show_study not in self.study().listeners:
            self.study().listeners.append(self.on_show_study)
        self.on_show_study()
        self.refresh_tasks()
        self.refresh_schedule()
        self.refresh_food()
        self.paint_water()
        # حال و رضایت فقط وقتی لود می‌شن که روز عوض شده (یا بار اول)
        if self._loaded_date != today():
            self._loaded_date = today()
            row = db.day_get(today())
            self._mood = row["mood"] if row and row["mood"] else ""
            self._sat = row["satisfaction"] if row and row["satisfaction"] else None
        self.paint_mood()
        self.paint_sat()

    def refresh_tasks(self):
        rows = db.q("SELECT * FROM tasks WHERE date=? ORDER BY id", (today(),))
        total, done = len(rows), sum(1 for r in rows if r["done"])
        self.lbl_prog.configure(text=fa(f"{done} از {total} انجام شده") if total else "")
        self.prog_bar.set(done / total if total else 0)

        clear(self.task_list)
        if not rows:
            sub(self.task_list, "برای امروز کاری ثبت نشده؛ از کادر بالا اضافه کن").pack(fill="x", padx=6, pady=8)
        imp = [r for r in rows if r["important"]]
        rest = [r for r in rows if not r["important"]]
        for head, items in (("سه کار مهم", imp), ("بقیه", rest)):
            if not items:
                continue
            sub(self.task_list, head, font=font(13)).pack(fill="x", padx=6, pady=(8, 0))
            for r in items:
                task_row(self.app, self.task_list, r)

        clear(self.foot)
        n = db.q("SELECT COUNT(*) AS c FROM tasks WHERE done=0 AND date<?", (today(),))[0]["c"]
        if n:
            lab = sub(self.foot, fa(f"{n} کار عقب‌افتاده داری · نمایش"))
            lab.configure(cursor="hand2", text_color=AMBER)
            lab.pack(fill="x")
            lab.bind("<Button-1>", lambda e: self.show_overdue())

    def refresh_schedule(self):
        clear(self.sched_list)
        events = db.q("SELECT * FROM schedule WHERE weekday=? ORDER BY start", (today_wd(),))
        busy = 0
        now = datetime.datetime.now().strftime("%H:%M")
        nxt = next((r["id"] for r in events if r["start"] >= now), None)
        for r in events:
            h1, m1 = (int(x) for x in r["start"].split(":"))
            h2, m2 = (int(x) for x in r["end"].split(":"))
            busy += max((h2 * 60 + m2) - (h1 * 60 + m1), 0)
            is_next = r["id"] == nxt
            row = ctk.CTkFrame(self.sched_list, fg_color="transparent")
            row.pack(fill="x", pady=5)
            ctk.CTkLabel(row, text=fa(r["start"]), font=FONT_S, text_color=MUTED, width=44).pack(side="right")
            box = ctk.CTkFrame(row, fg_color=AMBER_L if is_next else ACCENT_L, corner_radius=8)
            box.pack(side="right", fill="x", expand=True, padx=(0, 8))
            ctk.CTkFrame(box, width=4, corner_radius=2, fg_color=AMBER if is_next else ACCENT
                         ).pack(side="right", fill="y", padx=(0, 0), pady=4)
            text = (f"قرار بعدی: {r['title']}" if is_next else r["title"]) + (f" · {r['place']}" if r["place"] else "")
            ctk.CTkLabel(box, text=text, font=font(13), anchor="e").pack(side="right", fill="x", expand=True,
                                                                         padx=10, pady=7)
        if not events:
            sub(self.sched_list, "امروز برنامه‌ای ثبت نشده").pack(fill="x", pady=8)
        self.lbl_free.configure(text="وقت آزاد: " + fmt_dur_fa(max(DAY_MIN - busy, 0) * 60))

    def refresh_food(self):
        goal = to_int(db.get_setting("goal", "2000"), 2000) or 2000
        rows = db.q("SELECT meal, COALESCE(SUM(calories),0) AS c FROM foodlog WHERE date=? GROUP BY meal", (today(),))
        by = {r["meal"]: r["c"] for r in rows}
        for name, lbl in self._meal_lbl.items():
            lbl.configure(text=fa(by[name]) if by.get(name) else "—")
        total = sum(by.values())
        self.lbl_cal.configure(text=fa(f"کالری امروز: {total} از {goal}") if total else fa(f"کالری امروز: — از {goal}"))
