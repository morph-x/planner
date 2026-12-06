"""تب «کارها»: افزودن سریع، ویرایش، فیلتر و گروه‌بندی بر اساس تاریخ."""
import customtkinter as ctk

import db
from constants import TAGS
from theme import ACCENT, ACCENT_H, FONT, FONT_B, FONT_S, MUTED, ON_ACCENT, RED, TEXT, font
from utils import clear, date_label, fa, parse_date, shift_date, today
from widgets import card, page_title, task_row
from .base import BaseTab

FILTERS = ["امروز", "آینده", "انجام‌نشده", "همه"]
DEFAULT_FILTER = "انجام‌نشده"


class TasksTab(BaseTab):
    NAME = "وظایف"

    def __init__(self, app, tab):
        self.edit_id = None   # اگر کاری در حال ویرایش باشد شناسه‌اش
        super().__init__(app, tab)

    def build(self, tab):
        page_title(tab, "وظایف", "کارها را اضافه کن، فیلتر کن و تیک بزن")
        form = card(tab)
        form.pack(fill="x", pady=(0, 10))

        r1 = ctk.CTkFrame(form, fg_color="transparent")
        r1.pack(fill="x", padx=14, pady=(14, 4))
        self.btn_add = ctk.CTkButton(r1, text="افزودن", font=font(13, True), width=110, height=44, corner_radius=12,
                                     fg_color=ACCENT, hover_color=ACCENT_H, text_color=ON_ACCENT, border_width=0,
                                     command=self.submit)
        self.btn_add.pack(side="left", padx=4)
        self.t_title = ctk.CTkEntry(r1, font=FONT, justify="right", height=44,
                                    placeholder_text="عنوان کار (Enter برای افزودن)")
        self.t_title.pack(side="right", fill="x", expand=True, padx=4)
        self.t_title.bind("<Return>", self.submit)

        r2 = ctk.CTkFrame(form, fg_color="transparent")
        r2.pack(fill="x", padx=14, pady=(2, 14))
        ctk.CTkLabel(r2, text="تاریخ:", font=FONT).pack(side="right", padx=4)
        self.t_date = ctk.CTkEntry(r2, font=FONT, width=110, height=36, justify="center")
        self.t_date.insert(0, today())
        self.t_date.pack(side="right", padx=4)
        self.t_date.bind("<Return>", self.submit)
        self._date_border = self.t_date.cget("border_color")
        self.t_date.bind("<KeyRelease>", lambda e: self.t_date.configure(border_color=self._date_border))
        for text, days in (("امروز", 0), ("فردا", 1), ("هفته بعد", 7)):
            ctk.CTkButton(r2, text=text, font=FONT_S, width=70, height=32,
                          command=lambda d=days: self.set_date(d)).pack(side="right", padx=2)
        self.t_tag = ctk.CTkOptionMenu(r2, values=["بدون برچسب"] + TAGS, font=FONT_S, width=120, height=32)
        self.t_tag.pack(side="right", padx=(14, 4))
        self.t_imp = ctk.CTkCheckBox(r2, text="واجب", font=FONT, width=70)
        self.t_imp.pack(side="right", padx=8)
        self.btn_cancel = ctk.CTkButton(r2, text="انصراف از ویرایش", font=FONT_S, height=32, width=120,
                                        command=self.cancel_edit)   # فقط موقع ویرایش دیده می‌شود

        bar = ctk.CTkFrame(tab, fg_color="transparent")
        bar.pack(fill="x")
        self.t_filter = ctk.CTkSegmentedButton(bar, values=FILTERS, font=FONT, command=self.on_filter, height=34)
        saved = db.get_setting("tasks_filter", DEFAULT_FILTER)
        self.t_filter.set(saved if saved in FILTERS else DEFAULT_FILTER)
        self.t_filter.pack(side="right")
        self.lbl_count = ctk.CTkLabel(bar, font=FONT, text_color=MUTED)
        self.lbl_count.pack(side="left", padx=4)

        self.t_list = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        self.t_list.pack(fill="both", expand=True, pady=6)

    # ---------- فرم ----------
    def set_date(self, days):
        self.t_date.delete(0, "end")
        self.t_date.insert(0, shift_date(days))
        self.t_date.configure(border_color=self._date_border)

    def submit(self, _e=None):
        title = self.t_title.get().strip()
        if not title:
            self.t_title.focus()
            return
        date = parse_date(self.t_date.get().strip() or today())
        if not date:
            # تاریخ نامعتبر: کادر قرمز می‌شود و کار ثبت نمی‌شود
            self.t_date.configure(border_color=RED)
            self.app.notify("تاریخ نامعتبره؛ مثل 1405/09/12 بنویس یا یکی از دکمه‌ها رو بزن")
            return
        self.t_date.delete(0, "end")
        self.t_date.insert(0, date)
        if self.edit_id:
            db.ex("UPDATE tasks SET title=?, date=?, important=?, tag=? WHERE id=?",
                  (title, date, self.t_imp.get(), self.tag_value(), self.edit_id))
            self.leave_edit()
            self.app.notify("✓ تغییر ذخیره شد", ms=1800)
        else:
            db.ex("INSERT INTO tasks(title, date, important, tag) VALUES(?,?,?,?)",
                  (title, date, self.t_imp.get(), self.tag_value()))
            self.t_title.delete(0, "end")
            self.t_imp.deselect()
            self.t_tag.set("بدون برچسب")
            self.app.notify("✓ کار اضافه شد", ms=1800)
        self.t_title.focus()
        self.refresh()

    def tag_value(self):
        v = self.t_tag.get()
        return v if v in TAGS else ""

    def start_edit(self, r):
        self.edit_id = r["id"]
        self.t_tag.set(r["tag"] if r["tag"] in TAGS else "بدون برچسب")
        self.t_title.delete(0, "end")
        self.t_title.insert(0, r["title"])
        self.t_date.delete(0, "end")
        self.t_date.insert(0, r["date"] or today())
        if r["important"]:
            self.t_imp.select()
        else:
            self.t_imp.deselect()
        self.btn_add.configure(text="ذخیره تغییر")
        self.btn_cancel.pack(side="left", padx=4)
        self.t_title.focus()

    def leave_edit(self):
        self.edit_id = None
        self.t_title.delete(0, "end")
        self.t_imp.deselect()
        self.btn_add.configure(text="افزودن")
        self.t_tag.set("بدون برچسب")
        self.btn_cancel.pack_forget()

    def cancel_edit(self):
        self.leave_edit()

    # ---------- فیلتر و لیست ----------
    def on_filter(self, value):
        db.set_setting("tasks_filter", value)
        self.refresh()

    def set_filter(self, value):
        self.t_filter.set(value)
        db.set_setting("tasks_filter", value)

    def refresh(self):
        clear(self.t_list)
        f, t = self.t_filter.get(), today()
        if f == "امروز":
            rows = db.q("SELECT * FROM tasks WHERE date=? ORDER BY done, important DESC, id", (t,))
        elif f == "آینده":
            rows = db.q("SELECT * FROM tasks WHERE date>? ORDER BY date, done, important DESC, id", (t,))
        elif f == "انجام‌نشده":
            rows = db.q("SELECT * FROM tasks WHERE done=0 ORDER BY date, important DESC, id")
        else:
            rows = db.q("SELECT * FROM tasks ORDER BY date, done, important DESC, id")

        left = db.q("SELECT COUNT(*) AS c FROM tasks WHERE done=0")[0]["c"]
        self.lbl_count.configure(text=fa(f"{left} کار انجام‌نشده") if left else "همه کارها انجام شده")

        if not rows:
            ctk.CTkLabel(self.t_list, text="کاری برای نمایش نیست", font=FONT, text_color=MUTED).pack(pady=20)
            return
        groups = {}
        for r in rows:
            groups.setdefault(r["date"] or "", []).append(r)
        for date, items in groups.items():
            late = date < t and any(not r["done"] for r in items)
            ctk.CTkLabel(self.t_list, text=fa(date_label(date) + ("  ·  عقب‌افتاده" if late else "")),
                         font=FONT_B, text_color=RED if late else TEXT).pack(anchor="e", padx=6, pady=(10, 2))
            for r in items:
                task_row(self.app, self.t_list, r, on_edit=self.start_edit)
