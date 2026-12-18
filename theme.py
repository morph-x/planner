"""رنگ‌ها، فونت‌ها و تم پیش‌فرض ویجت‌ها (طبق ماکت پلنر). برای تغییر ظاهر کل برنامه فقط همین فایل را عوض کن."""
import os
import sys

import customtkinter as ctk

# ---------- فونت وزیرمتن (داخل پوشه fonts همراه برنامه است) ----------
_FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


def _load_bundled_fonts():
    """Register bundled fonts privately for this process on Windows and Linux."""
    if not os.path.isdir(_FONT_DIR):
        return
    paths = [os.path.join(_FONT_DIR, name) for name in ("Vazirmatn-Regular.ttf", "Vazirmatn-Bold.ttf")]
    paths = [p for p in paths if os.path.exists(p)]
    if not paths:
        return
    try:
        import ctypes
        if sys.platform.startswith("win"):
            for path in paths:
                ctypes.windll.gdi32.AddFontResourceExW(path, 0x10, 0)   # FR_PRIVATE
        elif sys.platform.startswith("linux"):
            fc = ctypes.CDLL("libfontconfig.so.1")
            fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            fc.FcConfigAppFontAddFile.restype = ctypes.c_int
            fc.FcInit()
            for path in paths:
                fc.FcConfigAppFontAddFile(None, os.fsencode(path))
    except Exception:
        pass


def _pick_family():
    try:
        import tkinter as tk
        from tkinter import font as tkfont
        root = tk.Tk()
        root.withdraw()
        fams = set(tkfont.families())
        root.destroy()
        for f in ("Vazirmatn", "Vazir", "Tahoma"):
            if f in fams:
                return f
    except Exception:
        pass
    return "Tahoma"


_load_bundled_fonts()
FAMILY = _pick_family()


def font(size=13, bold=False):
    return (FAMILY, size, "bold") if bold else (FAMILY, size)


FONT = font(13)
FONT_B = font(15, True)
FONT_S = font(12)

# ---------- پالت ماکت: (حالت روشن، حالت تیره) ----------
BG        = ("#F1F3ED", "#141A17")   # پس‌زمینه پنجره
SURFACE   = ("#FFFEF8", "#1C2420")   # کارت‌ها و نوار کناری
CARD      = ("#F1F3ED", "#26302B")   # ردیف‌های داخل کارت
TEXT      = ("#193931", "#E6EFEA")
MUTED     = ("#48675C", "#9DB5AB")
LINE      = ("#D3DDD2", "#34423B")   # حاشیه کارت‌ها
LINE_H    = ("#A9BDB1", "#4A5C53")   # حاشیه ورودی‌ها و دکمه‌ها
ACCENT    = ("#287863", "#3FA088")   # رنگ تأکیدی ماکت
ACCENT_H  = ("#1F6350", "#4FB596")
ACCENT_D  = ("#1D5C4A", "#8FD6BF")   # متن روی پس‌زمینه سبز روشن
ACCENT_L  = ("#E3EFE8", "#24362E")   # پس‌زمینه سبز روشن (ردیف فعال، برنامه)
PILL      = ("#DDE9E2", "#2C3D35")
TRACK     = ("#DDE5DE", "#2C3832")   # زمینه نوار پیشرفت
AMBER     = ("#C98A12", "#D9A441")
AMBER_L   = ("#FFF4DE", "#3A3220")
AMBER_M   = ("#FFF1D6", "#3A3220")
WATER     = ("#4B8FA8", "#5FA6C0")
WATER_F   = ("#8EC3D6", "#3E6F82")
WHITE     = ("#FFFFFF", "#1C2420")   # ورودی‌ها و دکمه‌های سفید
RED       = ("#E5736B", "#D4605A")
YELLOW    = ("#C98A12", "#D9A441")
ON_ACCENT = ("#FFFFFF", "#FFFFFF")

# نام‌های قدیمی تا بقیه فایل‌ها نشکنند
FILL, FILL_H = LINE, LINE_H
GREEN, GREEN_S, GREEN_L = ACCENT, ACCENT_H, ACCENT_L
YELLOW_L = AMBER_L
LINE_H2 = LINE_H


def _detect_linux_dpi_scale():
    """Return Linux Xft DPI scale relative to 96 DPI, or 1.0."""
    if not sys.platform.startswith("linux"):
        return 1.0
    try:
        import subprocess
        out = subprocess.check_output(["xrdb", "-query"], text=True, stderr=subprocess.DEVNULL, timeout=1)
        for line in out.splitlines():
            if line.startswith("Xft.dpi:"):
                dpi = float(line.split(":", 1)[1].strip())
                if dpi > 96:
                    return dpi / 96.0
    except Exception:
        pass
    return 1.0


def _apply_linux_dpi_scaling():
    """Match CustomTkinter widget/window scaling to Xft.dpi on Linux without double-scaling fonts."""
    scale = _detect_linux_dpi_scale()
    if scale <= 1.01:
        return
    try:
        import tkinter as tk
        from customtkinter.windows.widgets.scaling import CTkScalingBaseClass

        # Cap scale so the default 1280x800 window still fits on screen.
        root = tk.Tk()
        root.withdraw()
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        root.destroy()
        scale = min(scale, sw / 1280.0, sh / 800.0)
        if scale <= 1.01:
            return

        ctk.set_widget_scaling(scale)
        ctk.set_window_scaling(scale)

        # Xft already scales font sizes by Xft.dpi on Linux; keep CTk font scaling at 1.0.
        if not getattr(CTkScalingBaseClass, "_planner_font_patched", False):
            def _apply_font_scaling_no_double(self, font):
                if type(font) is tuple:
                    if len(font) == 1:
                        return font
                    if len(font) == 2:
                        return font[0], -abs(round(font[1]))
                    return font[0], -abs(round(font[1])), font[2:]
                if isinstance(font, ctk.CTkFont):
                    return font.create_scaled_tuple(1.0)
                return font

            CTkScalingBaseClass._apply_font_scaling = _apply_font_scaling_no_double
            CTkScalingBaseClass._planner_font_patched = True
    except Exception:
        pass


def apply_theme():
    """رنگ و گردی پیش‌فرض ویجت‌ها را به تم ماکت تغییر می‌دهد."""
    import rtl
    _apply_linux_dpi_scaling()
    rtl.install()
    t = ctk.ThemeManager.theme

    def put(widget, **kw):
        d = t.setdefault(widget, {})
        for k, v in kw.items():
            d[k] = list(v) if isinstance(v, tuple) else v

    put("CTk", fg_color=BG)
    put("CTkFrame", corner_radius=16, fg_color=SURFACE, top_fg_color=SURFACE, border_color=LINE)
    put("CTkButton", corner_radius=10, fg_color=WHITE, hover_color=ACCENT_L, text_color=TEXT,
        text_color_disabled=MUTED, border_width=1, border_color=LINE_H)
    put("CTkLabel", text_color=TEXT)
    put("CTkEntry", corner_radius=12, border_width=1, fg_color=WHITE, border_color=LINE_H,
        text_color=TEXT, placeholder_text_color=MUTED)
    put("CTkCheckBox", corner_radius=5, border_width=1, fg_color=ACCENT, border_color=LINE_H,
        hover_color=ACCENT, checkmark_color=ON_ACCENT, text_color=TEXT, text_color_disabled=MUTED)
    put("CTkSwitch", fg_color=LINE_H, progress_color=ACCENT, button_color=("#FFFFFF", "#F4F4F5"),
        button_hover_color=("#FFFFFF", "#F4F4F5"), text_color=TEXT)
    put("CTkProgressBar", corner_radius=6, fg_color=TRACK, progress_color=ACCENT, border_color=LINE)
    put("CTkSlider", fg_color=TRACK, progress_color=ACCENT, button_color=ACCENT, button_hover_color=ACCENT_H)
    put("CTkOptionMenu", corner_radius=10, fg_color=WHITE, button_color=ACCENT_L, button_hover_color=PILL,
        text_color=TEXT)
    put("CTkComboBox", corner_radius=10, border_width=1, fg_color=WHITE, border_color=LINE_H,
        button_color=ACCENT_L, button_hover_color=PILL, text_color=TEXT, text_color_disabled=MUTED)
    put("CTkScrollbar", fg_color="transparent", button_color=LINE_H, button_hover_color=MUTED)
    put("CTkSegmentedButton", corner_radius=10, fg_color=PILL, selected_color=ACCENT,
        selected_hover_color=ACCENT_H, unselected_color=PILL, unselected_hover_color=ACCENT_L, text_color=TEXT)
    put("DropdownMenu", fg_color=WHITE, hover_color=ACCENT_L, text_color=TEXT)
