"""AI Planner tab: Gemini API key (OS keyring), personal rules, daily workloads, and diff review."""
import json
import threading

import customtkinter as ctk

import ai_planner
import db
from constants import WEEK
from theme import (ACCENT, ACCENT_D, ACCENT_H, ACCENT_L, AMBER, AMBER_L, CARD, FONT, FONT_B, FONT_S, LINE,
                   LINE_H, MUTED, ON_ACCENT, PILL, RED, SURFACE, TEXT, WHITE, font)
from utils import clear, fa
from widgets import card, day_chip, page_title, pill
from .base import BaseTab


def _fmt_task(t):
    """Format a task dict into a concise Persian summary line."""
    parts = [t["title"]]
    if t.get("date"):
        parts.append(fa(t["date"]))
    if t.get("minutes"):
        parts.append(fa(f"{t['minutes']} دقیقه"))
    if t.get("tag"):
        parts.append(t["tag"])
    if t.get("important"):
        parts.append("★ واجب")
    return "  ·  ".join(parts)


def _fmt_sched(s):
    """Format a schedule dict into a concise Persian summary line."""
    wd = WEEK[s["weekday"]] if 0 <= (s.get("weekday") or 0) < 7 else ""
    parts = [f"{s.get('kind', '')}: {s.get('title', '')}".strip(": "), wd, fa(f"{s['start']} تا {s['end']}")]
    if s.get("place"):
        parts.append(s["place"])
    return "  ·  ".join(p for p in parts if p)


class AIPlannerTab(BaseTab):
    NAME = "دستیار هوشمند"

    def build(self, tab):
        self.agent = ai_planner.PlannerAgent()
        self._busy = False
        self._proposal = None
        self._warnings = []
        self._task_checks = []
        self._sched_checks = []
        self._days = []
        self._wl_menus = {}

        page_title(tab, "دستیار هوشمند", "برنامه‌ریزی هفتگی با Gemini — پیش‌نمایش و تایید تغییرات قبل از ثبت")

        body = ctk.CTkFrame(tab, fg_color="transparent")
        body.pack(fill="both", expand=True)

        # Left column: diff preview and 3-action review controls (Accept / Reject / Request changes)
        left = card(body)
        left.pack(side="left", fill="both", expand=True, padx=(7, 0))

        # Right column: API key, standing rules, weekly workload, subjects, Generate button
        right_card = card(body)
        right_card.pack(side="right", fill="both", expand=True, padx=(0, 7))
        right = ctk.CTkScrollableFrame(right_card, fg_color="transparent")
        right.pack(fill="both", expand=True, padx=4, pady=4)

        self._build_controls(right)
        self._build_review_panel(left)
        self._update_key_status()
        self._set_review_enabled(False)

    # ---------- Right column: user configuration & inputs ----------

    def _build_controls(self, parent):
        # 1. API key (stored in OS keyring) & model selector
        ctk.CTkLabel(parent, text="تنظیمات Gemini (ذخیره امن در سیستم)", font=FONT_B, anchor="e").pack(
            fill="x", padx=8, pady=(4, 4))

        key_row = ctk.CTkFrame(parent, fg_color="transparent")
        key_row.pack(fill="x", padx=8, pady=(0, 4))
        self.key_entry = ctk.CTkEntry(key_row, font=FONT, show="•", justify="left",
                                      placeholder_text="کلید API Gemini را وارد کن")
        self.key_entry.pack(side="right", fill="x", expand=True, padx=(4, 0))
        ctk.CTkButton(key_row, text="ذخیره", width=62, font=FONT_S, fg_color=ACCENT, hover_color=ACCENT_H,
                      text_color=ON_ACCENT, border_width=0, command=self._save_key).pack(side="right", padx=2)
        ctk.CTkButton(key_row, text="حذف", width=54, font=FONT_S, text_color=RED,
                      command=self._clear_key).pack(side="right", padx=2)

        meta_row = ctk.CTkFrame(parent, fg_color="transparent")
        meta_row.pack(fill="x", padx=8, pady=(0, 8))
        self.key_status = ctk.CTkLabel(meta_row, text="", font=FONT_S, text_color=MUTED, anchor="e")
        self.key_status.pack(side="right")

        saved_model = db.get_setting("ai_model", ai_planner.DEFAULT_MODEL)
        if saved_model not in ai_planner.MODELS:
            saved_model = ai_planner.DEFAULT_MODEL
        self.model_menu = ctk.CTkOptionMenu(meta_row, values=ai_planner.MODELS, font=FONT_S, width=165,
                                            command=lambda v: db.set_setting("ai_model", v))
        self.model_menu.set(saved_model)
        self.model_menu.pack(side="left")
        ctk.CTkLabel(meta_row, text="مدل:", font=FONT_S, text_color=MUTED).pack(side="left", padx=(0, 6))

        # 2. Standing personal planning rules
        ctk.CTkLabel(parent, text="قوانین کلی من (ثابت)", font=FONT_B, anchor="e").pack(fill="x", padx=8, pady=(4, 2))
        self.rules_box = ctk.CTkTextbox(parent, height=74, font=FONT, corner_radius=10,
                                        fg_color=WHITE, border_width=1, border_color=LINE_H, text_color=TEXT)
        self.rules_box.pack(fill="x", padx=8, pady=(0, 8))
        saved_rules = db.get_setting("ai_rules", "")
        if saved_rules:
            self.rules_box.insert("1.0", saved_rules)
        self.rules_box.bind("<FocusOut>", lambda _e: self._save_inputs())

        # 3. Per-day workload selector (next 7 days)
        ctk.CTkLabel(parent, text="حجم کاری هر روز (استراحت / سبک / متوسط / سنگین)", font=FONT_B, anchor="e").pack(
            fill="x", padx=8, pady=(2, 4))
        self.wl_frame = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=10)
        self.wl_frame.pack(fill="x", padx=8, pady=(0, 8))

        # 4. Subjects & contents for this week
        ctk.CTkLabel(parent, text="درس‌ها و محتوای این هفته", font=FONT_B, anchor="e").pack(
            fill="x", padx=8, pady=(2, 2))
        self.subjects_box = ctk.CTkTextbox(parent, height=104, font=FONT, corner_radius=10,
                                           fg_color=WHITE, border_width=1, border_color=LINE_H, text_color=TEXT)
        self.subjects_box.pack(fill="x", padx=8, pady=(0, 8))
        saved_subjects = db.get_setting("ai_subjects", "")
        if saved_subjects:
            self.subjects_box.insert("1.0", saved_subjects)
        self.subjects_box.bind("<FocusOut>", lambda _e: self._save_inputs())

        # 5. Generate button & status line
        self.btn_generate = ctk.CTkButton(
            parent, text="ساخت برنامه پیشنهادی", font=font(13, True), height=42,
            fg_color=ACCENT, hover_color=ACCENT_H, text_color=ON_ACCENT, border_width=0,
            command=self._on_generate,
        )
        self.btn_generate.pack(fill="x", padx=8, pady=(2, 4))
        self.status_lbl = ctk.CTkLabel(parent, text="", font=FONT_S, text_color=MUTED, anchor="e")
        self.status_lbl.pack(fill="x", padx=8, pady=(0, 4))

    # ---------- Left column: VS Code-style diff review ----------

    def _build_review_panel(self, parent):
        hdr = ctk.CTkFrame(parent, fg_color="transparent")
        hdr.pack(fill="x", padx=12, pady=(10, 4))
        ctk.CTkLabel(hdr, text="پیش‌نمایش تغییرات پیشنهادی", font=FONT_B).pack(side="right")
        self.count_lbl = ctk.CTkLabel(hdr, text="", font=FONT_S, text_color=MUTED)
        self.count_lbl.pack(side="left")

        self.summary_lbl = ctk.CTkLabel(parent, text="", font=FONT_S, text_color=MUTED, anchor="e", justify="right")
        self.summary_lbl.pack(fill="x", padx=12, pady=(0, 4))

        self.diff_list = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        self.diff_list.pack(fill="both", expand=True, padx=8, pady=(2, 6))

        # Bottom review bar: Accept / Reject / Request changes
        bar = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=12)
        bar.pack(fill="x", padx=10, pady=(2, 10))

        act_row = ctk.CTkFrame(bar, fg_color="transparent")
        act_row.pack(fill="x", padx=8, pady=(8, 4))
        self.btn_accept = ctk.CTkButton(
            act_row, text="تایید و اعمال", font=font(13, True), height=38,
            fg_color=ACCENT, hover_color=ACCENT_H, text_color=ON_ACCENT, border_width=0,
            command=self._on_accept,
        )
        self.btn_accept.pack(side="right", fill="x", expand=True, padx=(4, 0))
        self.btn_reject = ctk.CTkButton(
            act_row, text="رد کردن", font=FONT, height=38, width=100, text_color=RED,
            command=self._on_reject,
        )
        self.btn_reject.pack(side="right", padx=(0, 4))

        rev_row = ctk.CTkFrame(bar, fg_color="transparent")
        rev_row.pack(fill="x", padx=8, pady=(4, 8))
        self.revise_entry = ctk.CTkEntry(
            rev_row, font=FONT, justify="right", height=38,
            placeholder_text="درخواست تغییر (مثلاً: فیزیک را ببر سه‌شنبه و پنجشنبه را سبک‌تر کن)",
        )
        self.revise_entry.pack(side="right", fill="x", expand=True, padx=(6, 0))
        self.revise_entry.bind("<Return>", lambda _e: self._on_revise())
        self.btn_revise = ctk.CTkButton(
            rev_row, text="اعمال اصلاح", font=FONT_S, height=38, width=96,
            command=self._on_revise,
        )
        self.btn_revise.pack(side="right")

    # ---------- Persistence & refresh ----------

    def _load_saved_workloads(self):
        try:
            raw = json.loads(db.get_setting("ai_workloads", "{}"))
            if isinstance(raw, dict):
                return raw
        except (TypeError, ValueError):
            pass
        return {}

    def _save_workloads(self):
        saved = self._load_saved_workloads()
        for d in self._days:
            menu = self._wl_menus.get(d["date"])
            if menu:
                saved[str(d["weekday"])] = menu.get()
        db.set_setting("ai_workloads", json.dumps(saved, ensure_ascii=False))

    def _save_inputs(self):
        db.set_setting("ai_rules", self.rules_box.get("1.0", "end").strip())
        db.set_setting("ai_subjects", self.subjects_box.get("1.0", "end").strip())
        self._save_workloads()

    def _rebuild_workload_rows(self):
        new_days = ai_planner.get_planning_days(7)
        if [d["date"] for d in new_days] == [d["date"] for d in self._days] and self._wl_menus:
            return
        self._days = new_days
        self._wl_menus = {}
        clear(self.wl_frame)
        saved = self._load_saved_workloads()
        for d in self._days:
            row = ctk.CTkFrame(self.wl_frame, fg_color="transparent")
            row.pack(fill="x", padx=8, pady=2)
            day_tag = f"{d['weekday_name']}  ·  {fa(d['date'])}"
            if d["offset"] == 0:
                day_tag = f"امروز ({day_tag})"
            ctk.CTkLabel(row, text=day_tag, font=FONT_S, anchor="e").pack(side="right")
            menu = ctk.CTkOptionMenu(
                row, values=ai_planner.WORKLOAD_NAMES, font=FONT_S, width=105, height=28,
                command=lambda _v: self._save_workloads(),
            )
            default_wl = saved.get(str(d["weekday"]), ai_planner.DEFAULT_WORKLOAD)
            if default_wl not in ai_planner.WORKLOAD_NAMES:
                default_wl = ai_planner.DEFAULT_WORKLOAD
            menu.set(default_wl)
            menu.pack(side="left")
            self._wl_menus[d["date"]] = menu

    def refresh(self):
        self._rebuild_workload_rows()
        self._update_key_status()
        if self._proposal is None:
            self._render_empty_diff()

    def on_close(self):
        self._save_inputs()

    # ---------- API key actions ----------

    def _update_key_status(self):
        has_key = bool(ai_planner.get_api_key())
        if has_key:
            self.key_status.configure(text="✓ کلید در گاوصندوق سیستم ذخیره است", text_color=ACCENT_D)
        else:
            self.key_status.configure(text="کلید API تنظیم نشده", text_color=MUTED)

    def _save_key(self):
        raw = self.key_entry.get().strip()
        if not raw:
            self.app.notify("ابتدا کلید API را وارد کن")
            return
        try:
            ai_planner.set_api_key(raw)
        except Exception as err:
            self.app.notify(f"خطا در ذخیره کلید: {err}", ms=4500)
            return
        self.key_entry.delete(0, "end")
        self._update_key_status()
        self.app.notify("✓ کلید API با امنیت در سیستم ذخیره شد")

    def _clear_key(self):
        ai_planner.delete_api_key()
        self.key_entry.delete(0, "end")
        self._update_key_status()
        self.app.notify("کلید API حذف شد")

    # ---------- Async Gemini calls ----------

    def _set_busy(self, busy, message=""):
        self._busy = busy
        state = "disabled" if busy else "normal"
        self.btn_generate.configure(state=state)
        self.status_lbl.configure(text=message)
        self._set_review_enabled((not busy) and (self._proposal is not None))

    def _set_review_enabled(self, enabled):
        state = "normal" if enabled else "disabled"
        self.btn_accept.configure(state=state)
        self.btn_reject.configure(state=state)
        self.btn_revise.configure(state=state)
        self.revise_entry.configure(state=state)

    def _on_generate(self):
        if self._busy:
            return
        api_key = ai_planner.get_api_key()
        if not api_key:
            self.app.notify("ابتدا کلید Gemini API را ذخیره کن", ms=3500)
            self.key_entry.focus()
            return
        subjects = self.subjects_box.get("1.0", "end").strip()
        if not subjects:
            self.app.notify("درس‌ها و محتوای این هفته را بنویس", ms=3500)
            self.subjects_box.focus()
            return

        self._save_inputs()
        rules = self.rules_box.get("1.0", "end").strip()
        workloads = {d["date"]: self._wl_menus[d["date"]].get() for d in self._days}
        prompt = ai_planner.build_planning_prompt(rules, subjects, workloads, self._days)
        model = self.model_menu.get()

        self._set_busy(True, "در حال ساخت برنامه با Gemini...")

        def worker():
            try:
                proposal, warnings = self.agent.generate(prompt, api_key=api_key, model=model)
            except Exception as err:
                self.app.after(0, lambda e=err: self._on_worker_error(e))
                return
            self.app.after(0, lambda p=proposal, w=warnings: self._on_worker_success(p, w))

        threading.Thread(target=worker, daemon=True).start()

    def _on_revise(self):
        if self._busy or self._proposal is None:
            return
        feedback = self.revise_entry.get().strip()
        if not feedback:
            self.revise_entry.focus()
            return
        api_key = ai_planner.get_api_key()
        if not api_key:
            self.app.notify("کلید API پیدا نشد")
            return
        model = self.model_menu.get()
        self._set_busy(True, "در حال اعمال اصلاحات درخواستی...")

        def worker():
            try:
                proposal, warnings = self.agent.revise(feedback, api_key=api_key, model=model)
            except Exception as err:
                self.app.after(0, lambda e=err: self._on_worker_error(e))
                return
            self.app.after(0, lambda p=proposal, w=warnings: self._on_worker_success(p, w, clear_revise=True))

        threading.Thread(target=worker, daemon=True).start()

    def _on_worker_error(self, err):
        self._set_busy(False, "")
        self.app.notify(f"خطای Gemini: {err}", ms=6000)

    def _on_worker_success(self, proposal, warnings, clear_revise=False):
        self._proposal = proposal
        self._warnings = warnings
        if clear_revise:
            self.revise_entry.delete(0, "end")
        self._render_diff()
        self._set_busy(False, "✓ پیش‌نمایش آماده است — تایید، رد یا اصلاح کن")

    # ---------- Diff rendering ----------

    def _render_empty_diff(self):
        clear(self.diff_list)
        self.count_lbl.configure(text="")
        self.summary_lbl.configure(text="")
        ctk.CTkLabel(
            self.diff_list,
            text="هنوز پیشنهادی ساخته نشده؛ قوانین، حجم روزانه و درس‌ها را وارد کن و «ساخت برنامه پیشنهادی» را بزن.",
            font=FONT, text_color=MUTED, justify="center",
        ).pack(pady=36, padx=12)

    def _render_diff(self):
        clear(self.diff_list)
        self._task_checks = []
        self._sched_checks = []
        p = self._proposal
        if not p:
            self._render_empty_diff()
            return

        t_list = p["task_changes"]
        s_list = p["schedule_changes"]
        total = len(t_list) + len(s_list)
        self.count_lbl.configure(text=fa(f"{total} تغییر پیشنهادی"))

        summary_parts = []
        if p.get("summary"):
            summary_parts.append(p["summary"])
        if self._warnings:
            summary_parts.append(fa(f"({len(self._warnings)} مورد نامعتبر نادیده گرفته شد)"))
        self.summary_lbl.configure(text="  ".join(summary_parts))

        if total == 0:
            ctk.CTkLabel(self.diff_list, text="هیچ تغییری پیشنهاد نشد.", font=FONT, text_color=MUTED).pack(pady=28)
            return

        if t_list:
            day_chip(self.diff_list, fa(f"وظایف ({len(t_list)})"), active=True).pack(anchor="e", pady=(6, 4), padx=4)
            for ch in t_list:
                var = self._add_diff_card(ch, _fmt_task)
                self._task_checks.append((var, ch))

        if s_list:
            day_chip(self.diff_list, fa(f"برنامه هفتگی ({len(s_list)})"), active=True).pack(
                anchor="e", pady=(10, 4), padx=4)
            for ch in s_list:
                var = self._add_diff_card(ch, _fmt_sched)
                self._sched_checks.append((var, ch))

    def _add_diff_card(self, change, formatter):
        op = change["op"]
        if op == "add":
            bg, border, badge_txt, badge_fg, badge_col = ACCENT_L, LINE, "+ افزودن", PILL, ACCENT_D
        elif op == "update":
            bg, border, badge_txt, badge_fg, badge_col = AMBER_L, AMBER, "~ ویرایش", SURFACE, AMBER
        else:
            bg, border, badge_txt, badge_fg, badge_col = CARD, RED, "- حذف", SURFACE, RED

        box = ctk.CTkFrame(self.diff_list, fg_color=bg, border_width=1, border_color=border, corner_radius=10)
        box.pack(fill="x", padx=4, pady=3)

        top = ctk.CTkFrame(box, fg_color="transparent")
        top.pack(fill="x", padx=8, pady=(6, 4))

        var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(top, text="", variable=var, width=20, checkbox_width=18, checkbox_height=18).pack(
            side="right", padx=(6, 0))
        pill(top, badge_txt, badge_fg, badge_col, size=11).pack(side="right", padx=(0, 6))

        if op == "add":
            ctk.CTkLabel(top, text=formatter(change["after"]), font=FONT, anchor="e").pack(
                side="right", fill="x", expand=True, padx=4)
        elif op == "delete":
            ctk.CTkLabel(top, text=formatter(change["before"]), font=FONT, text_color=RED, anchor="e").pack(
                side="right", fill="x", expand=True, padx=4)
        else:
            # Show before -> after clearly for updates
            ctk.CTkLabel(top, text=f"بعد: {formatter(change['after'])}", font=FONT, anchor="e").pack(
                side="right", fill="x", expand=True, padx=4)
            ctk.CTkLabel(box, text=f"قبل: {formatter(change['before'])}", font=FONT_S, text_color=MUTED,
                         anchor="e").pack(fill="x", padx=36, pady=(0, 6))

        return var

    # ---------- Accept / Reject ----------

    def _on_accept(self):
        if self._busy or not self._proposal:
            return
        sel_tasks = [ch for var, ch in self._task_checks if var.get()]
        sel_sched = [ch for var, ch in self._sched_checks if var.get()]
        if not sel_tasks and not sel_sched:
            self.app.notify("حداقل یک مورد را تیک بزن")
            return

        snapshot = ai_planner.apply_proposal(sel_tasks, sel_sched)
        count = len(sel_tasks) + len(sel_sched)

        self._proposal = None
        self._warnings = []
        self.agent.reset()
        self._render_empty_diff()
        self._set_review_enabled(False)
        self.status_lbl.configure(text="")

        def undo():
            ai_planner.undo_applied(snapshot)
            self.app.refresh_current()
            self.app.notify("تغییرات هوش مصنوعی برگردانده شد")

        self.app.notify(fa(f"✓ {count} تغییر در برنامه اعمال شد"), undo=undo, ms=8000)

    def _on_reject(self):
        if self._busy:
            return
        self._proposal = None
        self._warnings = []
        self.agent.reset()
        self.revise_entry.delete(0, "end")
        self._render_empty_diff()
        self._set_review_enabled(False)
        self.status_lbl.configure(text="")
        self.app.notify("پیشنهاد رد شد")
