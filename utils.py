"""توابع کمکی مشترک بین تب‌ها."""
import datetime
import re

import jdatetime

from constants import FA_MONTHS, WEEK


def today():
    return jdatetime.date.today().strftime("%Y/%m/%d")


def today_wd():
    return jdatetime.date.today().weekday()  # شنبه = 0


def clear(frame):
    for w in frame.winfo_children():
        w.destroy()


def to_int(text, default=0):
    try:
        return int(str(text).strip())
    except ValueError:
        return default


def fmt_hms(sec):
    sec = int(sec)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def fmt_dur(sec):
    h, m = divmod(int(sec) // 60, 60)
    if h and m:
        return f"{h} ساعت و {m} دقیقه"
    if h:
        return f"{h} ساعت"
    return f"{m} دقیقه"


DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def parse_date(text):
    """تاریخ شمسی را به شکل استاندارد 1405/09/05 برمی‌گرداند؛ اگر نامعتبر بود None.
    ورودی‌های مجاز: 1405/9/5 ، 1405-09-05 ، 1405.9.5 و ارقام فارسی."""
    t = str(text).strip().translate(DIGITS)
    parts = re.split(r"[/\-.]", t)
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return None
    y, m, d = (int(p) for p in parts)
    if not 1300 <= y <= 1500:      # جلوی اشتباه گرفتن تاریخ میلادی را می‌گیرد
        return None
    try:
        return jdatetime.date(y, m, d).strftime("%Y/%m/%d")
    except ValueError:
        return None


def shift_date(days):
    """تاریخ شمسی امروز + days روز (به شکل 1405/09/05)."""
    return (jdatetime.date.today() + datetime.timedelta(days=days)).strftime("%Y/%m/%d")


def date_label(text):
    """برچسب خوانا برای تاریخ: «امروز (شنبه 1405/09/12)»، «فردا (...)» و غیره."""
    d = parse_date(text or "")
    if not d:
        return "بدون تاریخ"
    y, m, dd = (int(x) for x in d.split("/"))
    jd = jdatetime.date(y, m, dd)
    full = f"{WEEK[jd.weekday()]} {d}"
    name = {-1: "دیروز", 0: "امروز", 1: "فردا", 2: "پس‌فردا"}.get((jd - jdatetime.date.today()).days)
    return f"{name} ({full})" if name else full


def parse_time(text):
    """ساعت را به شکل استاندارد 08:30 برمی‌گرداند؛ اگر نامعتبر بود None.
    ورودی‌های مجاز: 8 ، 8:30 ، 08:30 ، 8.30 و ارقام فارسی."""
    t = str(text).strip().translate(DIGITS).replace(".", ":").replace("٫", ":")
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?", t)
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2) or 0)
    if h > 23 or mi > 59:
        return None
    return f"{h:02d}:{mi:02d}"


FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa(value):
    """عدد یا متن را با ارقام فارسی برمی‌گرداند."""
    return str(value).translate(FA_DIGITS)


def date_fa():
    """مثل «پنجشنبه ۱۲ آذر ۱۴۰۵»."""
    d = jdatetime.date.today()
    return fa(f"{WEEK[d.weekday()]} {d.day} {FA_MONTHS[d.month - 1]} {d.year}")


def fmt_clock(sec):
    """۲۵:۰۰ برای شمارش معکوس."""
    sec = max(int(sec), 0)
    return fa(f"{sec // 60:02d}:{sec % 60:02d}")


def fmt_dur_fa(sec):
    return fa(fmt_dur(sec))


def parse_quick(text):
    """از متن ثبت سریع «مهلت» و «مدت» را درمی‌آورد.
    مثال: «تا پنجشنبه فصل سه رو بخونم» ← مهلت پنجشنبه. «۲ ساعت ریاضی» ← مدت ۱۲۰ دقیقه.
    خروجی: (تاریخ یا None، برچسب مهلت یا None، دقیقه یا 0)"""
    t = str(text).translate(DIGITS)
    date = label = None
    m = re.search(r"تا\s+(امروز|فردا|پس\s*فردا|پس‌فردا|شنبه|یکشنبه|یک‌شنبه|دوشنبه|سه\s*شنبه|سه‌شنبه|"
                  r"چهارشنبه|پنج\s*شنبه|پنجشنبه|جمعه)", t)
    if m:
        w = re.sub(r"[\s\u200c]", "", m.group(1))
        days = {"امروز": 0, "فردا": 1, "پسفردا": 2}.get(w)
        if days is None:
            names = [re.sub(r"[\s\u200c]", "", x) for x in WEEK]
            if w in names:
                days = (names.index(w) - today_wd()) % 7
        if days is not None:
            date = shift_date(days)
            label = m.group(1)
    mins = 0
    mm = re.search(r"(\d+)\s*(ساعت|دقیقه)", t)
    if mm:
        mins = int(mm.group(1)) * (60 if mm.group(2) == "ساعت" else 1)
    return date, label, mins
