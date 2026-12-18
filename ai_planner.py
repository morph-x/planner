"""Gemini-powered weekly planner backend with OS keyring storage and diff review."""
import datetime
import json
import re

import jdatetime
import keyring
from keyring.errors import KeyringError

import db
from constants import KINDS, TAGS, WEEK
from utils import parse_date, parse_time

KEYRING_SERVICE = "planner-app"
KEYRING_USER = "gemini_api_key"

DEFAULT_MODEL = "gemini-4-hydrogen"
MODELS = [
    "gemini-4-hydrogen",
    "gemini-4-neon",
    "gemini-3.5-flash-lite",
    "gemini-4-carbon",
]

# Persian UI labels mapped to suggested daily study/work minutes
WORKLOAD_LEVELS = [
    ("استراحت", 0),
    ("سبک", 60),
    ("متوسط", 150),
    ("سنگین", 240),
]
WORKLOAD_MINUTES = dict(WORKLOAD_LEVELS)
WORKLOAD_NAMES = [name for name, _ in WORKLOAD_LEVELS]
DEFAULT_WORKLOAD = "متوسط"

DEFAULT_SYSTEM_INSTRUCTION = """You are an AI study and daily-life planning assistant built into a desktop Planner app.

Your job is to propose a concrete, realistic weekly plan by suggesting changes to:
1. `task_changes`: items in the `tasks` table (title, Jalali date YYYY/MM/DD, minutes, tag, important).
2. `schedule_changes`: recurring weekly time blocks in the `schedule` table (kind, title, weekday 0..6 where 0=Saturday..6=Friday, start HH:MM, end HH:MM, place).

Strict rules:
- Use ONLY the exact Jalali dates (YYYY/MM/DD) provided in the 7-day calendar table. Never invent or calculate dates on your own.
- Respect the user's per-day workload targets (Off=0 min, Light~60 min, Mid~150 min, Heavy~240 min). Do not assign tasks to Off days unless the user explicitly asks.
- Respect the user's standing personal rules and existing busy schedule blocks; avoid overlapping times in `schedule_changes`.
- Break subjects and contents into focused, actionable sessions (typically 30-90 minutes) with clear titles naming both the subject and the specific topic.
- Allowed task tags: "کار", "دانشگاه", "شخصی", or "".
- Allowed schedule kinds: "کلاس", "ساعت کاری", "دانشگاه".
- For `op="update"` or `op="delete"`, you MUST provide an existing numeric `id` from the current tasks/schedule list. Only update or delete existing items when requested or clearly required; otherwise use `op="add"`.
- Write `summary` and new item titles in the same language as the user's subjects/rules (default Persian if mixed/unclear).
- Return ONLY valid JSON matching the requested schema.
"""

PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "task_changes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "op": {"type": "string", "enum": ["add", "update", "delete"]},
                    "id": {"type": "integer"},
                    "title": {"type": "string"},
                    "date": {"type": "string"},
                    "minutes": {"type": "integer"},
                    "tag": {"type": "string"},
                    "important": {"type": "boolean"},
                },
                "required": ["op"],
            },
        },
        "schedule_changes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "op": {"type": "string", "enum": ["add", "update", "delete"]},
                    "id": {"type": "integer"},
                    "kind": {"type": "string"},
                    "title": {"type": "string"},
                    "weekday": {"type": "integer"},
                    "start": {"type": "string"},
                    "end": {"type": "string"},
                    "place": {"type": "string"},
                },
                "required": ["op"],
            },
        },
    },
    "required": ["summary", "task_changes", "schedule_changes"],
}


# ---------- OS Keyring API key management ----------

def get_api_key():
    """Read the saved Gemini API key from the OS keyring, or return None."""
    try:
        key = keyring.get_password(KEYRING_SERVICE, KEYRING_USER)
        return key.strip() if key else None
    except KeyringError:
        return None


def set_api_key(api_key):
    """Store the Gemini API key in the OS keyring."""
    cleaned = (api_key or "").strip()
    if not cleaned:
        raise ValueError("API key cannot be empty.")
    keyring.set_password(KEYRING_SERVICE, KEYRING_USER, cleaned)


def delete_api_key():
    """Remove the Gemini API key from the OS keyring if present."""
    try:
        keyring.delete_password(KEYRING_SERVICE, KEYRING_USER)
    except KeyringError:
        pass


# ---------- Planning window & context ----------

def get_planning_days(num_days=7):
    """Return the next `num_days` Jalali days starting from today."""
    base = jdatetime.date.today()
    days = []
    for offset in range(num_days):
        d = base + datetime.timedelta(days=offset)
        days.append({
            "offset": offset,
            "date": d.strftime("%Y/%m/%d"),
            "weekday": d.weekday(),  # 0=Saturday .. 6=Friday
            "weekday_name": WEEK[d.weekday()],
        })
    return days


def build_planning_prompt(rules, subjects, day_workloads, days):
    """Build the initial prompt containing dates, workloads, existing items, and user rules."""
    dates = [d["date"] for d in days]
    placeholders = ",".join("?" for _ in dates)
    existing_tasks = db.q(
        f"SELECT id, title, date, minutes, tag, important, done FROM tasks "
        f"WHERE date IN ({placeholders}) OR date IS NULL OR date='' ORDER BY date, id",
        tuple(dates),
    )
    existing_sched = db.q(
        "SELECT id, kind, title, weekday, start, end, place FROM schedule ORDER BY weekday, start"
    )

    lines = ["=== TARGET 7-DAY CALENDAR & WORKLOAD ==="]
    for d in days:
        wl = day_workloads.get(d["date"], DEFAULT_WORKLOAD)
        mins = WORKLOAD_MINUTES.get(wl, 150)
        lines.append(
            f"- {d['date']} ({d['weekday_name']}, weekday={d['weekday']}): workload={wl} (~{mins} min)"
        )

    lines.append("\n=== EXISTING WEEKLY SCHEDULE (BUSY BLOCKS) ===")
    if existing_sched:
        for r in existing_sched:
            wname = WEEK[r["weekday"]] if 0 <= (r["weekday"] or 0) < 7 else "?"
            place = f" @ {r['place']}" if r["place"] else ""
            lines.append(
                f"- id={r['id']} | {wname} (weekday={r['weekday']}) {r['start']}-{r['end']} | "
                f"{r['kind']}: {r['title']}{place}"
            )
    else:
        lines.append("(none)")

    lines.append("\n=== EXISTING TASKS IN THIS WINDOW ===")
    if existing_tasks:
        for r in existing_tasks:
            status = "done" if r["done"] else "todo"
            lines.append(
                f"- id={r['id']} | {r['date'] or 'no-date'} | {r['title']} | "
                f"{r['minutes'] or 0}m | tag={r['tag'] or ''} | important={bool(r['important'])} | {status}"
            )
    else:
        lines.append("(none)")

    lines.append("\n=== USER STANDING RULES ===")
    lines.append(rules.strip() if rules and rules.strip() else "(none)")

    lines.append("\n=== SUBJECTS & CONTENTS TO PLAN ===")
    lines.append(subjects.strip())

    lines.append("\nPropose the weekly plan as JSON matching the schema.")
    return "\n".join(lines)


# ---------- Response parsing & validation ----------

def _extract_json(text):
    """Parse JSON from model text output, tolerating optional markdown fences."""
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    return json.loads(raw)


def validate_proposal(data):
    """Validate and normalize raw JSON proposal against current DB rows.

    Returns `(proposal, warnings)` where each change carries a `before` snapshot
    for `update`/`delete` operations so the UI can display an accurate diff.
    """
    if not isinstance(data, dict):
        raise ValueError("Model response is not a JSON object.")

    warnings = []
    tasks_by_id = {
        r["id"]: dict(r)
        for r in db.q("SELECT id, title, date, minutes, tag, important, done FROM tasks")
    }
    sched_by_id = {
        r["id"]: dict(r)
        for r in db.q("SELECT id, kind, title, weekday, start, end, place FROM schedule")
    }

    task_changes = []
    for item in data.get("task_changes") or []:
        if not isinstance(item, dict):
            continue
        op = item.get("op")
        if op not in ("add", "update", "delete"):
            warnings.append(f"Skipped task change with unknown op: {op!r}")
            continue

        if op == "add":
            title = str(item.get("title") or "").strip()
            if not title:
                warnings.append("Skipped task addition with empty title.")
                continue
            date_str = parse_date(item.get("date") or "") or ""
            if item.get("date") and not date_str:
                warnings.append(f"Task '{title}': ignored invalid Jalali date {item.get('date')!r}.")
            mins = max(0, int(item.get("minutes") or 0))
            tag = str(item.get("tag") or "").strip()
            if tag and tag not in TAGS:
                tag = ""
            task_changes.append({
                "op": "add",
                "id": None,
                "before": None,
                "after": {
                    "title": title,
                    "date": date_str,
                    "minutes": mins,
                    "tag": tag,
                    "important": int(bool(item.get("important"))),
                },
            })
        else:
            rid = item.get("id")
            if not isinstance(rid, int) or rid not in tasks_by_id:
                warnings.append(f"Skipped task {op} for missing id={rid!r}.")
                continue
            before = tasks_by_id[rid]
            if op == "delete":
                task_changes.append({"op": "delete", "id": rid, "before": before, "after": None})
            else:
                after = dict(before)
                if item.get("title"):
                    after["title"] = str(item["title"]).strip()
                if "date" in item and item["date"] is not None:
                    parsed = parse_date(item["date"])
                    if parsed:
                        after["date"] = parsed
                if "minutes" in item and item["minutes"] is not None:
                    after["minutes"] = max(0, int(item["minutes"]))
                if "tag" in item and item["tag"] is not None:
                    t = str(item["tag"]).strip()
                    after["tag"] = t if t in TAGS else ""
                if "important" in item and item["important"] is not None:
                    after["important"] = int(bool(item["important"]))
                task_changes.append({"op": "update", "id": rid, "before": before, "after": after})

    schedule_changes = []
    for item in data.get("schedule_changes") or []:
        if not isinstance(item, dict):
            continue
        op = item.get("op")
        if op not in ("add", "update", "delete"):
            warnings.append(f"Skipped schedule change with unknown op: {op!r}")
            continue

        if op == "add":
            title = str(item.get("title") or "").strip()
            wd = item.get("weekday")
            start = parse_time(item.get("start") or "")
            end = parse_time(item.get("end") or "")
            if not title or not isinstance(wd, int) or not (0 <= wd <= 6) or not start or not end or end <= start:
                warnings.append(f"Skipped invalid schedule addition: {title or '(untitled)'}.")
                continue
            kind = str(item.get("kind") or "").strip()
            if kind not in KINDS:
                kind = KINDS[0]
            schedule_changes.append({
                "op": "add",
                "id": None,
                "before": None,
                "after": {
                    "kind": kind,
                    "title": title,
                    "weekday": wd,
                    "start": start,
                    "end": end,
                    "place": str(item.get("place") or "").strip(),
                },
            })
        else:
            rid = item.get("id")
            if not isinstance(rid, int) or rid not in sched_by_id:
                warnings.append(f"Skipped schedule {op} for missing id={rid!r}.")
                continue
            before = sched_by_id[rid]
            if op == "delete":
                schedule_changes.append({"op": "delete", "id": rid, "before": before, "after": None})
            else:
                after = dict(before)
                if item.get("kind") in KINDS:
                    after["kind"] = item["kind"]
                if item.get("title"):
                    after["title"] = str(item["title"]).strip()
                if isinstance(item.get("weekday"), int) and 0 <= item["weekday"] <= 6:
                    after["weekday"] = item["weekday"]
                if item.get("start"):
                    ps = parse_time(item["start"])
                    if ps:
                        after["start"] = ps
                if item.get("end"):
                    pe = parse_time(item["end"])
                    if pe:
                        after["end"] = pe
                if "place" in item and item["place"] is not None:
                    after["place"] = str(item["place"]).strip()
                if after["end"] <= after["start"]:
                    warnings.append(f"Skipped schedule update id={rid}: end time must be after start.")
                    continue
                schedule_changes.append({"op": "update", "id": rid, "before": before, "after": after})

    proposal = {
        "summary": str(data.get("summary") or "").strip(),
        "task_changes": task_changes,
        "schedule_changes": schedule_changes,
    }
    return proposal, warnings


# ---------- Transactional DB apply & undo ----------

def apply_proposal(task_changes, schedule_changes):
    """Apply selected task and schedule changes to SQLite.

    Returns a rollback snapshot that can be passed to `undo_applied()`.
    """
    snapshot = {
        "inserted_tasks": [],
        "updated_tasks": [],
        "deleted_tasks": [],
        "inserted_schedule": [],
        "updated_schedule": [],
        "deleted_schedule": [],
    }
    with db._conn() as conn:
        for ch in task_changes:
            op = ch["op"]
            if op == "add":
                a = ch["after"]
                cur = conn.execute(
                    "INSERT INTO tasks(title, date, important, done, tag, minutes) VALUES(?,?,?,0,?,?)",
                    (a["title"], a["date"], a["important"], a["tag"], a["minutes"]),
                )
                snapshot["inserted_tasks"].append(cur.lastrowid)
            elif op == "update":
                a = ch["after"]
                snapshot["updated_tasks"].append(dict(ch["before"]))
                conn.execute(
                    "UPDATE tasks SET title=?, date=?, important=?, tag=?, minutes=? WHERE id=?",
                    (a["title"], a["date"], a["important"], a["tag"], a["minutes"], ch["id"]),
                )
            elif op == "delete":
                snapshot["deleted_tasks"].append(dict(ch["before"]))
                conn.execute("DELETE FROM tasks WHERE id=?", (ch["id"],))

        for ch in schedule_changes:
            op = ch["op"]
            if op == "add":
                a = ch["after"]
                cur = conn.execute(
                    "INSERT INTO schedule(kind, title, weekday, start, end, place) VALUES(?,?,?,?,?,?)",
                    (a["kind"], a["title"], a["weekday"], a["start"], a["end"], a["place"]),
                )
                snapshot["inserted_schedule"].append(cur.lastrowid)
            elif op == "update":
                a = ch["after"]
                snapshot["updated_schedule"].append(dict(ch["before"]))
                conn.execute(
                    "UPDATE schedule SET kind=?, title=?, weekday=?, start=?, end=?, place=? WHERE id=?",
                    (a["kind"], a["title"], a["weekday"], a["start"], a["end"], a["place"], ch["id"]),
                )
            elif op == "delete":
                snapshot["deleted_schedule"].append(dict(ch["before"]))
                conn.execute("DELETE FROM schedule WHERE id=?", (ch["id"],))

    return snapshot


def undo_applied(snapshot):
    """Revert a previously applied batch of task and schedule changes."""
    with db._conn() as conn:
        for tid in snapshot.get("inserted_tasks", []):
            conn.execute("DELETE FROM tasks WHERE id=?", (tid,))
        for r in snapshot.get("updated_tasks", []):
            conn.execute(
                "UPDATE tasks SET title=?, date=?, important=?, done=?, tag=?, minutes=? WHERE id=?",
                (r["title"], r["date"], r["important"], r["done"], r["tag"], r["minutes"], r["id"]),
            )
        for r in snapshot.get("deleted_tasks", []):
            conn.execute(
                "INSERT OR REPLACE INTO tasks(id, title, date, important, done, tag, minutes) VALUES(?,?,?,?,?,?,?)",
                (r["id"], r["title"], r["date"], r["important"], r["done"], r["tag"], r["minutes"]),
            )

        for sid in snapshot.get("inserted_schedule", []):
            conn.execute("DELETE FROM schedule WHERE id=?", (sid,))
        for r in snapshot.get("updated_schedule", []):
            conn.execute(
                "UPDATE schedule SET kind=?, title=?, weekday=?, start=?, end=?, place=? WHERE id=?",
                (r["kind"], r["title"], r["weekday"], r["start"], r["end"], r["place"], r["id"]),
            )
        for r in snapshot.get("deleted_schedule", []):
            conn.execute(
                "INSERT OR REPLACE INTO schedule(id, kind, title, weekday, start, end, place) VALUES(?,?,?,?,?,?,?)",
                (r["id"], r["kind"], r["title"], r["weekday"], r["start"], r["end"], r["place"]),
            )


# ---------- Stateful Gemini Interactions client ----------

class PlannerAgent:
    """Manages a multi-turn Gemini planning/revision session via the Interactions API."""

    def __init__(self):
        self.interaction_id = None

    def reset(self):
        self.interaction_id = None

    def _call(self, prompt, api_key, model, previous_id=None):
        from google import genai

        client = genai.Client(api_key=api_key)
        kwargs = {
            "model": model or DEFAULT_MODEL,
            "input": prompt,
            "system_instruction": DEFAULT_SYSTEM_INSTRUCTION,
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": PLAN_SCHEMA,
            },
        }
        if previous_id:
            kwargs["previous_interaction_id"] = previous_id

        interaction = client.interactions.create(**kwargs)
        self.interaction_id = getattr(interaction, "id", None)
        text = getattr(interaction, "output_text", None)
        if not text:
            raise RuntimeError("Gemini returned an empty response.")
        parsed = _extract_json(text)
        return validate_proposal(parsed)

    def generate(self, prompt, api_key, model=DEFAULT_MODEL):
        """Start a fresh planning session and return `(proposal, warnings)`."""
        self.interaction_id = None
        return self._call(prompt, api_key=api_key, model=model, previous_id=None)

    def revise(self, feedback, api_key, model=DEFAULT_MODEL):
        """Send user change requests in the active session and return the updated proposal."""
        if not self.interaction_id:
            raise RuntimeError("No active plan to revise. Generate a plan first.")
        prompt = (
            "Revise the previous proposed plan based on this user feedback, and return the "
            "complete updated JSON proposal (not a partial diff):\n\n"
            f"{feedback.strip()}"
        )
        return self._call(prompt, api_key=api_key, model=model, previous_id=self.interaction_id)
