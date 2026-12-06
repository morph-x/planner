import os
import shutil
import sqlite3


def _data_dir():
    """پوشه ثابت داده‌ها: %APPDATA%\\Planner (روی ویندوز). بعد از ساخت exe هم پاک نمی‌شود."""
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    d = os.path.join(base, "Planner")
    os.makedirs(d, exist_ok=True)
    return d


DB_PATH = os.path.join(_data_dir(), "planner.db")

# اگر قبلاً دیتابیس کنار فایل کد ساخته شده بود، یک‌بار به پوشه جدید منتقل (کپی) می‌شود
_OLD_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "planner.db")
if not os.path.exists(DB_PATH) and os.path.exists(_OLD_DB):
    shutil.copy2(_OLD_DB, DB_PATH)


def _conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS tasks(
            id INTEGER PRIMARY KEY, title TEXT NOT NULL, date TEXT,
            important INTEGER DEFAULT 0, done INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS days(
            date TEXT PRIMARY KEY, mood TEXT, satisfaction INTEGER, note TEXT);
        CREATE TABLE IF NOT EXISTS schedule(
            id INTEGER PRIMARY KEY, kind TEXT, title TEXT, weekday INTEGER,
            start TEXT, end TEXT, place TEXT);
        CREATE TABLE IF NOT EXISTS diet(
            id INTEGER PRIMARY KEY, weekday INTEGER, meal TEXT,
            food TEXT, calories INTEGER);
        CREATE TABLE IF NOT EXISTS foodlog(
            id INTEGER PRIMARY KEY, date TEXT, meal TEXT,
            food TEXT, calories INTEGER);
        CREATE TABLE IF NOT EXISTS study(
            id INTEGER PRIMARY KEY, date TEXT, subject TEXT, seconds INTEGER);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS water(date TEXT PRIMARY KEY, cups INTEGER DEFAULT 0);
        """)
        # ستون‌های جدید برای دیتابیس‌های قدیمی (برچسب و مدت کار)
        cols = {r[1] for r in c.execute("PRAGMA table_info(tasks)")}
        if "tag" not in cols:
            c.execute("ALTER TABLE tasks ADD COLUMN tag TEXT DEFAULT ''")
        if "minutes" not in cols:
            c.execute("ALTER TABLE tasks ADD COLUMN minutes INTEGER DEFAULT 0")


def q(sql, params=()):
    """Run a SELECT and return a list of rows."""
    with _conn() as c:
        return c.execute(sql, params).fetchall()


def ex(sql, params=()):
    """Run INSERT/UPDATE/DELETE."""
    with _conn() as c:
        c.execute(sql, params)


def get_setting(key, default=None):
    r = q("SELECT value FROM settings WHERE key=?", (key,))
    return r[0]["value"] if r else default


def set_setting(key, value):
    ex("INSERT OR REPLACE INTO settings(key, value) VALUES(?, ?)", (key, str(value)))


def day_get(date):
    """رکورد حال‌وهوای یک روز (یا None)."""
    r = q("SELECT * FROM days WHERE date=?", (date,))
    return r[0] if r else None


def day_set(date, **fields):
    """فقط فیلدهای داده‌شده (mood, satisfaction, note) را عوض می‌کند و بقیه دست‌نخورده می‌ماند."""
    old = day_get(date)
    cur = {"mood": old["mood"] if old else "", "satisfaction": old["satisfaction"] if old else None,
           "note": old["note"] if old else ""}
    cur.update(fields)
    ex("INSERT OR REPLACE INTO days(date, mood, satisfaction, note) VALUES(?,?,?,?)",
       (date, cur["mood"], cur["satisfaction"], cur["note"]))
