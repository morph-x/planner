"""پلنر من: پنجره اصلی با نوار کناری سمت راست (طبق ماکت). هر صفحه در پوشه tabs/ است و ظاهر کل برنامه در theme.py."""
import customtkinter as ctk

import db
from icons import icon_image
from tabs import TAB_CLASSES
from theme import (ACCENT, ACCENT_D, ACCENT_L, BG, FAMILY, FONT, FONT_S, LINE, MUTED, PILL, SURFACE, TEXT,
                   apply_theme, font)
from utils import parse_date

NAV_ICONS = ["today", "tasks", "calendar", "study", "diet", "review"]
NAV_NORMAL = ("#3E5A50", "#B7CCC2")
NAV_ACTIVE = ("#1D5C4A", "#8FD6BF")


class Pages:
    """جایگزین CTkTabview: صفحه‌ها را عوض می‌کند و نام صفحه فعلی را نگه می‌دارد."""

    def __init__(self, host, names):
        self.frames = {n: ctk.CTkFrame(host, fg_color="transparent", corner_radius=0) for n in names}
        self.current = None

    def tab(self, name):
        return self.frames[name]

    def get(self):
        return self.current

    def set(self, name):
        if name == self.current:
            return
        if self.current:
            self.frames[self.current].pack_forget()
        self.frames[name].pack(fill="both", expand=True)
        self.current = name


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self._toast_job = None
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        db.init()
        self.fix_task_dates()
        ctk.set_appearance_mode(db.get_setting("theme", "light"))
        self.title("پلنر من")
        self.geometry("1280x800")
        self.minsize(1100, 680)
        self.configure(fg_color=BG)

        names = [c.NAME for c in TAB_CLASSES]

        # ----- نوار کناری (سمت راست) -----
        side = ctk.CTkFrame(self, width=210, corner_radius=0, fg_color=SURFACE)
        side.pack(side="right", fill="y")
        side.pack_propagate(False)
        ctk.CTkFrame(self, width=1, corner_radius=0, fg_color=LINE).pack(side="right", fill="y")
        ctk.CTkLabel(side, text="پلنر من", font=font(19, True), text_color=ACCENT, anchor="e"
                     ).pack(fill="x", padx=22, pady=(24, 14))
        self.nav = {}
        for name, ic in zip(names, NAV_ICONS):
            img = {
                False: icon_image(ic, NAV_NORMAL[0], NAV_NORMAL[1]),
                True: icon_image(ic, NAV_ACTIVE[0], NAV_ACTIVE[1]),
            }
            b = ctk.CTkButton(side, text=name, image=img[False], compound="right", anchor="e", height=44,
                              corner_radius=10, font=FONT, fg_color="transparent", border_width=0,
                              hover_color=ACCENT_L, text_color=NAV_NORMAL,
                              command=lambda n=name: self.show_tab(n))
            b.pack(fill="x", padx=14, pady=2)
            self.nav[name] = (b, img)

        self.theme_sw = ctk.CTkSwitch(side, text="تم تیره", font=FONT_S, command=self.toggle_theme)
        self.theme_sw.pack(side="bottom", anchor="e", padx=22, pady=18)
        if db.get_setting("theme", "light") == "dark":
            self.theme_sw.select()

        # ----- محتوا -----
        main = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        main.pack(side="left", fill="both", expand=True)

        # نوار پیام پایین پنجره (ارتفاعش ثابت است تا چیدمان نپرد)
        self.status = ctk.CTkFrame(main, fg_color="transparent", height=34, corner_radius=0)
        self.status.pack(side="bottom", fill="x", padx=24, pady=(0, 6))
        self.status.pack_propagate(False)
        self.status_label = ctk.CTkLabel(self.status, text="", font=FONT, text_color=MUTED)
        self.status_label.pack(side="right")
        self.status_undo = ctk.CTkButton(self.status, text="برگردان", font=FONT, width=80, height=26)

        host = ctk.CTkFrame(main, fg_color="transparent", corner_radius=0)
        host.pack(fill="both", expand=True, padx=24, pady=(20, 4))
        self.tabs = Pages(host, names)
        self.pages = [cls(self, self.tabs.tab(cls.NAME)) for cls in TAB_CLASSES]
        self._reshow_job = None

        for i, cls in enumerate(TAB_CLASSES[:9], start=1):
            self.bind(f"<Control-Key-{i}>", lambda e, n=cls.NAME: self.show_tab(n))
        self.show_tab(TAB_CLASSES[0].NAME)

    # ---------- صفحه‌ها ----------
    def page(self, name):
        return next(p for p in self.pages if p.NAME == name)

    def show_tab(self, name):
        self.tabs.set(name)
        for n, (b, img) in self.nav.items():
            on = n == name
            b.configure(fg_color=ACCENT_L if on else "transparent", text_color=NAV_ACTIVE if on else NAV_NORMAL,
                        image=img[on], font=font(13, on))
        self.refresh_current()

    def refresh_current(self):
        """فقط صفحه‌ای را که دیده می‌شود به‌روز می‌کند؛ بقیه موقع باز شدن خودشان به‌روز می‌شوند."""
        name = self.tabs.get()
        for page in self.pages:
            if page.NAME == name:
                page.refresh()

    # ---------- پیام پایین پنجره ----------
    def notify(self, text, undo=None, ms=None):
        """پیام کوتاه پایین پنجره؛ با undo یک دکمه «برگردان» هم دارد."""
        if self._toast_job:
            self.after_cancel(self._toast_job)
        self.status_label.configure(text=text, text_color=TEXT)
        if undo:
            def run():
                self._clear_status()
                undo()
            self.status_undo.configure(command=run)
            self.status_undo.pack(side="right", padx=10)
        else:
            self.status_undo.pack_forget()
        self._toast_job = self.after(ms or (6000 if undo else 2500), self._clear_status)

    def _clear_status(self):
        self._toast_job = None
        self.status_label.configure(text="")
        self.status_undo.pack_forget()

    # ---------- عمومی ----------
    def fix_task_dates(self):
        """تاریخ کارهای قبلی که با فرمت غیراستاندارد ثبت شده‌اند را یک‌بار اصلاح می‌کند."""
        for r in db.q("SELECT id, date FROM tasks"):
            nd = parse_date(r["date"] or "")
            if nd and nd != r["date"]:
                db.ex("UPDATE tasks SET date=? WHERE id=?", (nd, r["id"]))

    def toggle_theme(self):
        mode = "dark" if self.theme_sw.get() else "light"
        ctk.set_appearance_mode(mode)
        db.set_setting("theme", mode)
        for page in self.pages:
            page.on_theme_change()

    def on_close(self):
        """بستن برنامه: جلسه در حال اجرا و یادداشتِ ذخیره‌نشده از بین نمی‌رود."""
        for page in self.pages:
            page.on_close()
        self.destroy()


if __name__ == "__main__":
    apply_theme()
    App().mainloop()
