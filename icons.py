"""آیکن‌های خطی نوار کناری (مثل ماکت) که با Pillow کشیده می‌شوند؛ نیازی به فایل تصویر نیست."""
import customtkinter as ctk
from PIL import Image, ImageDraw

S = 8            # بزرگ‌نمایی برای لبه‌های نرم
N = 24 * S


def _hex(c):
    return c


def _p(pts):
    return [(x * S, y * S) for x, y in pts]


def _line(d, pts, color, w=2):
    pts = _p(pts)
    d.line(pts, fill=color, width=w * S, joint="curve")
    r = w * S / 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=color)


def _rect(d, box, color, r=1, w=2):
    x0, y0, x1, y1 = (v * S for v in box)
    d.rounded_rectangle((x0, y0, x1, y1), radius=r * S, outline=color, width=w * S)


def _bez(p0, p1, p2, p3, n=16):
    out = []
    for i in range(n + 1):
        t = i / n
        a = (1 - t) ** 3; b = 3 * (1 - t) ** 2 * t; c = 3 * (1 - t) * t ** 2; e = t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + e * p3[0],
                    a * p0[1] + b * p1[1] + c * p2[1] + e * p3[1]))
    return out


def draw_icon(name, color):
    im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if name == "today":
        for x, y in ((3, 3), (14, 3), (3, 14), (14, 14)):
            _rect(d, (x, y, x + 7, y + 7), color, r=1)
    elif name == "tasks":
        for y, x1 in ((6, 20), (12, 20), (18, 14)):
            _line(d, [(4, y), (x1, y)], color)
    elif name == "calendar":
        _rect(d, (3, 5, 21, 21), color, r=2)
        _line(d, [(3, 10), (21, 10)], color)
        _line(d, [(8, 3), (8, 7)], color)
        _line(d, [(16, 3), (16, 7)], color)
    elif name == "study":
        r = 8 * S
        cx, cy = 12 * S, 13 * S
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=2 * S)
        _line(d, [(12, 9), (12, 13), (15, 15)], color)
        _line(d, [(9, 3), (15, 3)], color)
    elif name == "diet":
        _line(d, [(6, 3), (6, 11)], color)
        _line(d, [(10, 3), (10, 11)], color)
        _line(d, [(6, 7), (10, 7)], color)
        _line(d, [(8, 11), (8, 21)], color)
        _line(d, _bez((17, 3), (15, 5), (15, 11), (17, 12)) + [(17, 21)], color)
    elif name == "review":
        _line(d, [(5, 4), (19, 4), (19, 20), (5, 20), (5, 4)], color)
        _line(d, [(9, 9), (15, 9)], color)
        _line(d, [(9, 13), (15, 13)], color)
    elif name == "ai":
        # Four-point sparkle icon
        _line(d, [(12, 3), (14, 10), (21, 12), (14, 14), (12, 21), (10, 14), (3, 12), (10, 10), (12, 3)], color)
    return im.resize((72, 72), Image.LANCZOS)


def icon_image(name, light_color, dark_color, size=18):
    return ctk.CTkImage(light_image=draw_icon(name, light_color),
                        dark_image=draw_icon(name, dark_color), size=(size, size))
