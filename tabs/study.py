"""صفحه «باهم درس بخونیم»: تایمر تمرکز (۲۵ دقیقه تمرکز + ۵ دقیقه استراحت) و ثبت جلسه‌های درس.
همین تایمر در کارت «باهم درس بخونیم» صفحه امروز هم نشان داده می‌شود (listeners)."""
import datetime
import time

import customtkinter as ctk
import jdatetime

import db
from constants import FOCUS_MIN, REST_MIN, WEEK
from theme import ACCENT, ACCENT_H, ACCENT_L, FONT, FONT_B, FONT_S, MUTED, ON_ACCENT, PILL, font
from utils import DIGITS, clear, fa, fmt_clock, fmt_dur, fmt_dur_fa, to_int, today
from widgets import card, card_header, day_chip, delete_with_undo, mini_row, page_title
from .base import BaseTab


class StudyTab(BaseTab):
    NAME = "باهم درس بخونیم"

    def __init__(self, app, tab):
        # وضعیت تایمر: idle / running / paused ، فاز: focus / rest
        self._st_state = "idle"
        self._phase = "focus"
        self._st_acc = 0.0          # ثانیه‌های جمع‌شده تا آخرین توقف
        self._st_t0 = 0.0           # لحظه شروع/ادامه (monotonic)
        self._st_date = None        # تاریخ شروع جلسه
        self._st_job = None
        self._st_confirm = False
        self._st_confirm_job = None
        self.listeners = []         # تابع‌هایی که با هر تغییر تایمر صدا زده می‌شوند (کارت صفحه امروز)
        super().__init__(app, tab)

    # ---------- ساخت ----------
    def build(self, tab):
        page_title(tab, "باهم درس بخونیم", f"{FOCUS_MIN} دقیقه تمرکز، {REST_MIN} دقیقه استراحت؛ جلسه‌ها خودکار ثبت می‌شن")

        box = card(tab)
        box.pack(fill="x", pady=(0, 12))
        self.st_clock = ctk.CTkLabel(box, text=fmt_clock(FOCUS_MIN * 60), font=font(52, True))
        self.st_clock.pack(pady=(16, 0))
        self.st_status = ctk.CTkLabel(box, text="آماده شروع", font=FONT, text_color=MUTED)
        self.st_status.pack()

        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(pady=(8, 2))
        ctk.CTkLabel(row, text="درس یا پروژه:", font=FONT).pack(side="right", padx=6)
        self.st_subject = ctk.CTkComboBox(row, values=[""], font=FONT, width=260, height=36, justify="right",
                                          command=lambda v: self.notify_listeners())
        self.st_subject.set("")
        self.st_subject.pack(side="right")

        btns = ctk.CTkFrame(box, fg_color="transparent")
        btns.pack(pady=(8, 18))
        self.st_toggle = ctk.CTkButton(btns, text="شروع", font=font(13, True), width=140, height=44,
                                       fg_color=ACCENT, hover_color=ACCENT_H, text_color=ON_ACCENT,
                                       border_width=0, command=self.st_toggle_click)
        self.st_toggle.pack(side="right", padx=4)
        self.st_stop = ctk.CTkButton(btns, text="پایان و ذخیره", font=FONT, width=140, height=44,
                                     state="disabled", command=self.st_finish)
        self.st_stop.pack(side="right", padx=4)
        self.st_cancel = ctk.CTkButton(btns, text="لغو", font=FONT, width=110, height=44,
                                       state="disabled", command=self.st_discard)
        self.st_cancel.pack(side="right", padx=4)

        sums = ctk.CTkFrame(tab, fg_color="transparent")
        sums.pack(fill="x", pady=(0, 12))
        sums.grid_columnconfigure((0, 1, 2), weight=1, uniform="ss")
        self.st_today, self.st_week, self.st_month = (ctk.CTkLabel(card(sums), text="", font=FONT_B) for _ in range(3))
        for col, lbl in zip((2, 1, 0), (self.st_today, self.st_week, self.st_month)):
            c = lbl.master
            c.grid(row=0, column=col, sticky="nsew", padx=4)
            lbl.pack(padx=8, pady=14)

        man = card(tab)
        man.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(man, text="ثبت دستی برای درس بالا (اگه تایمر نزدی):", font=FONT).pack(side="right", padx=16, pady=12)
        self.st_min = ctk.CTkEntry(man, font=FONT, width=90, height=36, justify="center", placeholder_text="دقیقه")
        self.st_min.pack(side="right", padx=4)
        self._st_min_border = self.st_min.cget("border_color")
        self.st_min.bind("<KeyRelease>", lambda e: self.st_min.configure(border_color=self._st_min_border))
        self.st_min.bind("<Return>", lambda e: self.st_add_manual())
        ctk.CTkButton(man, text="ثبت", font=font(13, True), width=80, height=36, fg_color=ACCENT,
                      hover_color=ACCENT_H, text_color=ON_ACCENT, border_width=0,
                      command=self.st_add_manual).pack(side="right", padx=4)

        self.st_list = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        self.st_list.pack(fill="both", expand=True)

    # ---------- شنونده‌ها ----------
    def notify_listeners(self):
        for fn in self.listeners:
            fn()

    def snapshot(self):
        """وضعیت فعلی برای نمایش در کارت صفحه امروز."""
        return {"clock": self.st_clock.cget("text"), "state": self._st_state, "phase": self._phase,
                "subject": self.st_subject.get().strip()}

    # ---------- تایمر ----------
    def target(self):
        return (FOCUS_MIN if self._phase == "focus" else REST_MIN) * 60

    def st_elapsed(self):
        if self._st_state == "running":
            return self._st_acc + (time.monotonic() - self._st_t0)
        return self._st_acc

    def st_remaining(self):
        return max(self.target() - self.st_elapsed(), 0)

    def st_show_clock(self):
        self.st_clock.configure(text=fmt_clock(round(self.st_remaining() + 0.49)))
        self.notify_listeners()

    def st_toggle_click(self):
        if self._st_state == "running":                    # توقف موقت
            self.st_pause()
        else:                                              # شروع یا ادامه
            if self._st_state == "idle":
                self._st_date = today()
                self._st_acc = 0.0
            self._st_t0 = time.monotonic()
            self._st_state = "running"
            self.st_tick()
        self.st_update_ui()

    def st_pause(self):
        if self._st_state != "running":
            return
        self._st_acc += time.monotonic() - self._st_t0
        self._st_state = "paused"
        self.st_stop_tick()
        self.st_show_clock()
        self.st_update_ui()

    def st_start(self):
        """برای دکمه «شروع» کارت صفحه امروز."""
        if self._st_state != "running":
            self.st_toggle_click()

    def st_tick(self):
        if self._st_state == "running" and self.st_remaining() <= 0:
            self.st_phase_done()
        self.st_show_clock()
        if self._st_job:
            self.app.after_cancel(self._st_job)
        self._st_job = self.app.after(250, self.st_tick) if self._st_state == "running" else None

    def st_stop_tick(self):
        if self._st_job:
            self.app.after_cancel(self._st_job)
            self._st_job = None

    def st_phase_done(self):
        """پایان شمارش معکوس: تمرکز ← ثبت جلسه و شروع استراحت؛ استراحت ← آماده شروع."""
        self.app.bell()
        if self._phase == "focus":
            db.ex("INSERT INTO study(date, subject, seconds) VALUES(?,?,?)",
                  (self._st_date or today(), self.st_subject.get().strip(), FOCUS_MIN * 60))
            self._phase = "rest"
            self._st_acc = 0.0
            self._st_t0 = time.monotonic()
            self.app.notify(f"✓ {fa(FOCUS_MIN)} دقیقه تمرکز ثبت شد؛ {fa(REST_MIN)} دقیقه استراحت", ms=5000)
            self.refresh()
        else:
            self.app.notify("استراحت تموم شد؛ آماده‌ای برای دور بعدی؟", ms=5000)
            self.st_reset()
        self.st_update_ui()

    def st_update_ui(self):
        idle = self._st_state == "idle"
        resting = self._phase == "rest"
        self.st_toggle.configure(text={"idle": "شروع", "running": "توقف موقت", "paused": "ادامه"}[self._st_state])
        self.st_status.configure(text={
            "idle": "آماده شروع",
            "running": "استراحت…" if resting else "در حال تمرکز…",
            "paused": "متوقف شده"}[self._st_state])
        self.st_stop.configure(state="disabled" if idle else "normal")
        self.st_cancel.configure(state="disabled" if idle else "normal")
        self.notify_listeners()

    def st_reset(self):
        self.st_stop_tick()
        self._st_state = "idle"
        self._phase = "focus"
        self._st_acc = 0.0
        self._st_date = None
        self.st_show_clock()
        self.st_update_ui()

    def st_finish(self):
        total = int(self.st_elapsed())
        date = self._st_date or today()
        subject = self.st_subject.get().strip()
        was_focus = self._phase == "focus"
        self.st_reset()
        if not was_focus:
            return
        if total < 60:
            self.st_status.configure(text="جلسه کمتر از ۱ دقیقه بود و ذخیره نشد")
            return
        db.ex("INSERT INTO study(date, subject, seconds) VALUES(?,?,?)", (date, subject, total))
        self.st_status.configure(text=f"ذخیره شد: {fmt_dur_fa(total)}")
        self.refresh()

    def st_discard(self):
        # دو کلیک برای جلوگیری از پاک شدن اشتباهی
        if not self._st_confirm:
            self._st_confirm = True
            self.st_cancel.configure(text="مطمئنی؟")
            self._st_confirm_job = self.app.after(3000, self._st_confirm_reset)
            return
        if self._st_confirm_job:
            self.app.after_cancel(self._st_confirm_job)
        self._st_confirm_reset()
        self.st_reset()

    def _st_confirm_reset(self):
        self._st_confirm = False
        self._st_confirm_job = None
        self.st_cancel.configure(text="لغو")

    def st_add_manual(self):
        mins = to_int(self.st_min.get().translate(DIGITS), 0)
        if not 1 <= mins <= 1440:
            self.st_min.configure(border_color="#d9534f")
            return
        db.ex("INSERT INTO study(date, subject, seconds) VALUES(?,?,?)",
              (today(), self.st_subject.get().strip(), mins * 60))
        self.st_min.delete(0, "end")
        self.app.notify(f"✓ {fmt_dur_fa(mins * 60)} ثبت شد", ms=1800)
        self.refresh()

    def del_study(self, sid):
        delete_with_undo(self.app, "study", sid, "جلسه حذف شد")

    # ---------- مجموع‌ها ----------
    @staticmethod
    def today_total():
        return db.q("SELECT COALESCE(SUM(seconds),0) AS s FROM study WHERE date=?", (today(),))[0]["s"]

    def refresh(self):
        # این تابع فقط خلاصه‌ها و لیست را به‌روز می‌کند؛ تایمر در حال اجرا را دست نمی‌زند
        y, m, d = (int(x) for x in today().split("/"))
        t = jdatetime.date(y, m, d)
        day = t.strftime("%Y/%m/%d")
        wk = (t - datetime.timedelta(days=t.weekday())).strftime("%Y/%m/%d")

        def total(where, params):
            return db.q(f"SELECT COALESCE(SUM(seconds),0) AS s FROM study WHERE {where}", params)[0]["s"]

        self.st_today.configure(text=f"امروز: {fmt_dur_fa(total('date=?', (day,)))}")
        self.st_week.configure(text=f"این هفته: {fmt_dur_fa(total('date>=? AND date<=?', (wk, day)))}")
        self.st_month.configure(text=f"این ماه: {fmt_dur_fa(total('date LIKE ?', (t.strftime('%Y/%m') + '/%',)))}")

        # پیشنهاد درس‌ها: درس‌هایی که قبلاً خوانده‌ای + کلاس‌های برنامه هفتگی
        subs = [r[0] for r in db.q("SELECT subject FROM study WHERE subject<>'' "
                                   "GROUP BY subject ORDER BY MAX(id) DESC LIMIT 15")]
        for r in db.q("SELECT DISTINCT title FROM schedule WHERE kind=?", ("کلاس",)):
            if r[0] and r[0] not in subs:
                subs.append(r[0])
        self.st_subject.configure(values=subs or [""])

        clear(self.st_list)
        day_chip(self.st_list, "جلسه‌های امروز", True).pack(anchor="e", pady=(4, 4), padx=2)
        rows = db.q("SELECT * FROM study WHERE date=? ORDER BY id", (day,))
        if not rows:
            ctk.CTkLabel(self.st_list, text="هنوز جلسه‌ای ثبت نشده", font=FONT, text_color=MUTED).pack(anchor="e", padx=6)
        for r in rows:
            mini_row(self.st_list, f"{r['subject'] or 'بدون عنوان'}: {fmt_dur_fa(r['seconds'])}",
                     lambda x=r["id"]: self.del_study(x))

        day_chip(self.st_list, "۷ روز اخیر").pack(anchor="e", pady=(14, 4), padx=2)
        start = (t - datetime.timedelta(days=6)).strftime("%Y/%m/%d")
        per_day = {r["date"]: r["s"] for r in db.q(
            "SELECT date, SUM(seconds) AS s FROM study WHERE date>=? AND date<=? GROUP BY date", (start, day))}
        for i in range(7):
            dd = t - datetime.timedelta(days=i)
            ds = dd.strftime("%Y/%m/%d")
            ctk.CTkLabel(self.st_list, text=fa(f"{WEEK[dd.weekday()]} {ds}:  ") + fmt_dur_fa(per_day.get(ds, 0)),
                         font=FONT).pack(anchor="e", padx=6)

    def on_close(self):
        """جلسه در حال اجرا موقع بستن برنامه ذخیره می‌شود."""
        for job in (self._st_job, self._st_confirm_job):
            if job:
                self.app.after_cancel(job)
        if self._st_state != "idle":
            self.st_finish()
