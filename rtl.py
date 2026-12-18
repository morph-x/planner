"""Fix Persian/Arabic text rendering (letter shaping and RTL order) for Tkinter on Linux.

Windows and macOS handle shaping and bidi natively, whereas Tkinter on Linux
renders Persian letters disconnected and backwards. This module only transforms
text for display; stored database values, app logic, and the window title stay untouched.
"""
import functools
import re
import sys
import tkinter as tk

import customtkinter as ctk

_BIDI_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
_INSTALLED = False


class _Shaped(str):
    """Marker subclass for already-shaped strings to avoid double-shaping in nested calls."""


_reshaper = None
_get_display = None

if sys.platform.startswith("linux"):
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display as _get_display

        _reshaper = arabic_reshaper.ArabicReshaper({
            "delete_harakat": False,
            "shift_harakat_position": False,
        })
    except ImportError:
        _reshaper = None
        _get_display = None


def shape(text):
    """Shape and reorder Persian/Arabic text for display on Linux only."""
    if (
        _reshaper is None
        or _get_display is None
        or not isinstance(text, str)
        or isinstance(text, _Shaped)
        or not text
        or not _BIDI_RE.search(text)
    ):
        return text
    lines = [_get_display(_reshaper.reshape(line), base_dir="R") for line in text.split("\n")]
    return _Shaped("\n".join(lines))


def _patch_text_attr(cls, attr="text", restore_cget=True):
    orig_init = cls.__init__
    orig_configure = cls.configure
    orig_cget = cls.cget

    @functools.wraps(orig_init)
    def _init(self, *args, **kwargs):
        if attr in kwargs and isinstance(kwargs[attr], str):
            val = kwargs[attr]
            if not isinstance(val, _Shaped):
                setattr(self, f"_rtl_raw_{attr}", val)
            kwargs[attr] = shape(val)
        return orig_init(self, *args, **kwargs)

    @functools.wraps(orig_configure)
    def _configure(self, *args, **kwargs):
        if attr in kwargs and isinstance(kwargs[attr], str):
            val = kwargs[attr]
            if not isinstance(val, _Shaped):
                setattr(self, f"_rtl_raw_{attr}", val)
            kwargs[attr] = shape(val)
        return orig_configure(self, *args, **kwargs)

    cls.__init__ = _init
    cls.configure = _configure

    if restore_cget:
        @functools.wraps(orig_cget)
        def _cget(self, attribute_name, *args, **kwargs):
            if attribute_name == attr and hasattr(self, f"_rtl_raw_{attr}"):
                return getattr(self, f"_rtl_raw_{attr}")
            return orig_cget(self, attribute_name, *args, **kwargs)

        cls.cget = _cget


def _patch_values_widget(cls):
    """For selection widgets: display shaped text, while get() and command return the raw value."""
    orig_init = cls.__init__
    orig_configure = cls.configure
    orig_set = cls.set
    orig_get = cls.get

    def _ensure_maps(self):
        if not hasattr(self, "_rtl_to_raw"):
            self._rtl_to_raw = {}
            self._rtl_to_disp = {}

    def _transform_kwargs(self, kwargs):
        _ensure_maps(self)
        if "values" in kwargs and kwargs["values"] is not None:
            disp_vals = []
            for v in kwargs["values"]:
                sv = shape(v)
                self._rtl_to_raw[sv] = v
                self._rtl_to_raw[str(sv)] = v
                self._rtl_to_disp[v] = sv
                disp_vals.append(sv)
            kwargs["values"] = disp_vals
        if "command" in kwargs and callable(kwargs["command"]):
            cb = kwargs["command"]
            kwargs["command"] = lambda val, _cb=cb: _cb(self._rtl_to_raw.get(val, val))

    @functools.wraps(orig_init)
    def _init(self, *args, **kwargs):
        _transform_kwargs(self, kwargs)
        return orig_init(self, *args, **kwargs)

    @functools.wraps(orig_configure)
    def _configure(self, *args, **kwargs):
        _transform_kwargs(self, kwargs)
        return orig_configure(self, *args, **kwargs)

    @functools.wraps(orig_set)
    def _set(self, value, *args, **kwargs):
        _ensure_maps(self)
        if isinstance(value, str):
            sv = self._rtl_to_disp.get(value, shape(value))
            self._rtl_to_raw.setdefault(str(sv), value)
            value = sv
        return orig_set(self, value, *args, **kwargs)

    @functools.wraps(orig_get)
    def _get(self, *args, **kwargs):
        _ensure_maps(self)
        val = orig_get(self, *args, **kwargs)
        return self._rtl_to_raw.get(val, val)

    cls.__init__ = _init
    cls.configure = _configure
    cls.set = _set
    cls.get = _get


def _patch_canvas():
    orig_create_text = tk.Canvas.create_text
    orig_itemconfigure = tk.Canvas.itemconfigure

    @functools.wraps(orig_create_text)
    def _create_text(self, *args, **kwargs):
        if "text" in kwargs and isinstance(kwargs["text"], str):
            kwargs["text"] = shape(kwargs["text"])
        return orig_create_text(self, *args, **kwargs)

    @functools.wraps(orig_itemconfigure)
    def _itemconfigure(self, tagOrId, cnf=None, **kwargs):
        if isinstance(cnf, dict) and "text" in cnf and isinstance(cnf["text"], str):
            cnf = dict(cnf)
            cnf["text"] = shape(cnf["text"])
        if "text" in kwargs and isinstance(kwargs["text"], str):
            kwargs["text"] = shape(kwargs["text"])
        return orig_itemconfigure(self, tagOrId, cnf, **kwargs)

    tk.Canvas.create_text = _create_text
    tk.Canvas.itemconfigure = _itemconfigure
    tk.Canvas.itemconfig = _itemconfigure


def install():
    """Enable the Linux RTL display patch (idempotent)."""
    global _INSTALLED
    if _INSTALLED or _reshaper is None or _get_display is None:
        return
    _INSTALLED = True

    for cls in (ctk.CTkLabel, ctk.CTkButton, ctk.CTkCheckBox, ctk.CTkSwitch):
        _patch_text_attr(cls, "text", restore_cget=True)
    _patch_text_attr(ctk.CTkEntry, "placeholder_text", restore_cget=False)

    for cls in (ctk.CTkOptionMenu, ctk.CTkSegmentedButton, ctk.CTkComboBox):
        _patch_values_widget(cls)

    _patch_canvas()
