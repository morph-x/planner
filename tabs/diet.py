"""تب «رژیم و کالری»: کالری‌شمار امروز (گروه‌بندی بر اساس وعده) و برنامه هفتگی رژیم."""
import customtkinter as ctk

import db
from constants import MEALS, WEEK
from theme import ACCENT, ACCENT_H, AMBER, FONT, FONT_B, FONT_S, MUTED, ON_ACCENT, RED, font
from utils import clear, fa, to_int, today, today_wd
from widgets import RBar, card, day_chip, delete_with_undo, mini_row, page_title
from .base import BaseTab


class DietTab(BaseTab):
    NAME = "رژیم و کالری"

    def build(self, tab):
        page_title(tab, "رژیم و کالری", "کالری‌شمار امروز و برنامه رژیم هفتگی")
        body = ctk.CTkFrame(tab, fg_color="transparent")
        body.pack(fill="both", expand=True)
        left = card(body)
        left.pack(side="left", fill="both", expand=True, padx=(7, 0))
        right = card(body)
        right.pack(side="right", fill="both", expand=True, padx=(0, 7))

        # کالری‌شمار (سمت راست)
        ctk.CTkLabel(right, text="کالری‌شمار امروز", font=FONT_B).pack(anchor="e", padx=8, pady=6)
        g = ctk.CTkFrame(right, fg_color="transparent")
        g.pack(fill="x", padx=8)
        self.goal = ctk.CTkEntry(g, width=80, justify="center", font=FONT)
        self.goal.insert(0, db.get_setting("goal", "2000"))
        self.goal.pack(side="right")
        self.goal.bind("<Return>", lambda e: self.save_goal())
        ctk.CTkLabel(g, text="هدف روزانه (کالری):", font=FONT).pack(side="right", padx=4)
        ctk.CTkButton(g, text="ثبت", width=50, font=FONT, command=self.save_goal).pack(side="right", padx=4)
        self.bar = RBar(right, height=8)
        self.bar.pack(fill="x", padx=8, pady=6)
        self.bar.set(0)
        self.cal_lbl = ctk.CTkLabel(right, font=FONT)
        self.cal_lbl.pack(anchor="e", padx=8)

        f = ctk.CTkFrame(right, fg_color="transparent")
        f.pack(fill="x", padx=8, pady=6)
        self.f_meal = ctk.CTkOptionMenu(f, values=MEALS, font=FONT, width=90)
        self.f_meal.pack(side="right", padx=2)
        self.f_food = ctk.CTkEntry(f, font=FONT, justify="right", placeholder_text="غذا", width=110)
        self.f_food.pack(side="right", padx=2, fill="x", expand=True)
        self.f_cal = ctk.CTkEntry(f, font=FONT, justify="center", placeholder_text="کالری", width=65)
        self.f_cal.pack(side="right", padx=2)
        ctk.CTkButton(f, text="افزودن", font=font(13, True), width=70, fg_color=ACCENT, hover_color=ACCENT_H,
                      text_color=ON_ACCENT, border_width=0, command=self.add_food).pack(side="right", padx=2)
        for e in (self.f_food, self.f_cal):
            e.bind("<Return>", self.add_food)
        self.log_list = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.log_list.pack(fill="both", expand=True, padx=8, pady=6)

        # برنامه رژیم (سمت چپ)
        ctk.CTkLabel(left, text="برنامه رژیم غذایی (اختیاری)", font=FONT_B).pack(anchor="e", padx=8, pady=6)
        d = ctk.CTkFrame(left, fg_color="transparent")
        d.pack(fill="x", padx=8)
        self.d_day = ctk.CTkOptionMenu(d, values=WEEK, font=FONT, width=90)
        self.d_day.set(WEEK[today_wd()])
        self.d_day.pack(side="right", padx=2)
        self.d_meal = ctk.CTkOptionMenu(d, values=MEALS, font=FONT, width=90)
        self.d_meal.pack(side="right", padx=2)
        d2 = ctk.CTkFrame(left, fg_color="transparent")
        d2.pack(fill="x", padx=8, pady=4)
        self.d_food = ctk.CTkEntry(d2, font=FONT, justify="right", placeholder_text="غذا", width=120)
        self.d_food.pack(side="right", padx=2, fill="x", expand=True)
        self.d_cal = ctk.CTkEntry(d2, font=FONT, justify="center", placeholder_text="کالری", width=65)
        self.d_cal.pack(side="right", padx=2)
        ctk.CTkButton(d2, text="افزودن", font=font(13, True), width=70, fg_color=ACCENT, hover_color=ACCENT_H,
                      text_color=ON_ACCENT, border_width=0, command=self.add_diet).pack(side="right", padx=2)
        for e in (self.d_food, self.d_cal):
            e.bind("<Return>", self.add_diet)
        ctk.CTkButton(left, text="افزودن برنامه امروز به کالری‌شمار", font=FONT,
                      command=self.diet_to_log).pack(padx=8, pady=4)
        self.diet_list = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self.diet_list.pack(fill="both", expand=True, padx=8, pady=6)

    def save_goal(self):
        db.set_setting("goal", to_int(self.goal.get(), 2000) or 2000)
        self.app.notify("✓ هدف روزانه ثبت شد", ms=1800)
        self.refresh()

    def add_food(self, _e=None):
        food = self.f_food.get().strip()
        if not food:
            self.f_food.focus()
            return
        db.ex("INSERT INTO foodlog(date, meal, food, calories) VALUES(?,?,?,?)",
              (today(), self.f_meal.get(), food, to_int(self.f_cal.get())))
        self.f_food.delete(0, "end")
        self.f_cal.delete(0, "end")
        self.f_food.focus()
        self.refresh()

    def add_diet(self, _e=None):
        food = self.d_food.get().strip()
        if not food:
            self.d_food.focus()
            return
        db.ex("INSERT INTO diet(weekday, meal, food, calories) VALUES(?,?,?,?)",
              (WEEK.index(self.d_day.get()), self.d_meal.get(), food, to_int(self.d_cal.get())))
        self.d_food.delete(0, "end")
        self.d_cal.delete(0, "end")
        self.d_food.focus()
        self.refresh()

    def diet_to_log(self):
        have = {(r["meal"], r["food"]) for r in db.q("SELECT meal, food FROM foodlog WHERE date=?", (today(),))}
        added = 0
        for r in db.q("SELECT * FROM diet WHERE weekday=?", (today_wd(),)):
            if (r["meal"], r["food"]) in have:   # با دوبار زدن دکمه، غذاها دو بار ثبت نمی‌شوند
                continue
            db.ex("INSERT INTO foodlog(date, meal, food, calories) VALUES(?,?,?,?)",
                  (today(), r["meal"], r["food"], r["calories"]))
            added += 1
        self.app.notify(f"✓ {added} غذا از برنامه امروز اضافه شد" if added else "برنامه امروز قبلاً اضافه شده یا خالیه")
        self.refresh()

    def del_row(self, table, rid):
        delete_with_undo(self.app, table, rid, "حذف شد")   # table فقط از کد خودمان می‌آید

    def refresh(self):
        goal = to_int(db.get_setting("goal", "2000"), 2000) or 2000
        clear(self.log_list)
        rows = db.q("SELECT * FROM foodlog WHERE date=? ORDER BY id", (today(),))
        total = sum(r["calories"] or 0 for r in rows)
        groups = {m: [] for m in MEALS}
        for r in rows:
            groups.setdefault(r["meal"], []).append(r)
        for meal, items in groups.items():
            if not items:
                continue
            sub = sum(r["calories"] or 0 for r in items)
            day_chip(self.log_list, fa(f"{meal}  ·  {sub} کالری")).pack(anchor="e", pady=(8, 2), padx=2)
            for r in items:
                mini_row(self.log_list, fa(f"{r['food']} ({r['calories']})"), lambda x=r["id"]: self.del_row("foodlog", x))
        if not rows:
            ctk.CTkLabel(self.log_list, text="هنوز چیزی برای امروز ثبت نشده", font=FONT,
                         text_color=MUTED).pack(pady=20)

        # رنگ تأکیدی تا ۹۰٪ هدف، بعد کهربایی، و بالاتر از هدف قرمز ملایم
        self.bar.set(min(total / goal, 1), color=ACCENT if total <= goal * 0.9 else (AMBER if total <= goal else RED))
        left = goal - total
        self.cal_lbl.configure(text=fa(f"{total} از {goal}  |  " + (f"{left} مانده" if left >= 0 else f"{-left} بیشتر")))

        clear(self.diet_list)
        for i, name in enumerate(WEEK):
            plan = db.q("SELECT * FROM diet WHERE weekday=? ORDER BY id", (i,))
            if plan:
                day_chip(self.diet_list, name + ("  (امروز)" if i == today_wd() else ""),
                         i == today_wd()).pack(anchor="e", pady=(8, 2))
            for r in plan:
                mini_row(self.diet_list, fa(f"{r['meal']}: {r['food']} ({r['calories']})"),
                         lambda x=r["id"]: self.del_row("diet", x))
