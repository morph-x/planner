"""Data collection and summaries for the statistics tab."""
import datetime

import jdatetime

import db


def _as_date(value):
    year, month, day = (int(part) for part in value.split("/"))
    return jdatetime.date(year, month, day)


def collect(days, end_date, moods):
    """Return one statistics record per Jalali date in the requested period."""
    end = _as_date(end_date)
    start = end - datetime.timedelta(days=days - 1)
    start_text = start.strftime("%Y/%m/%d")

    daily = {}
    for row in db.q(
        "SELECT date, mood, satisfaction FROM days WHERE date>=? AND date<=?",
        (start_text, end_date),
    ):
        daily[row["date"]] = {
            "mood": row["mood"],
            "sat": row["satisfaction"],
        }

    calories = {
        row["date"]: row["cal"]
        for row in db.q(
            "SELECT date, COALESCE(SUM(calories), 0) AS cal FROM foodlog "
            "WHERE date>=? AND date<=? GROUP BY date",
            (start_text, end_date),
        )
    }
    study = {
        row["date"]: row["seconds"]
        for row in db.q(
            "SELECT date, COALESCE(SUM(seconds), 0) AS seconds FROM study "
            "WHERE date>=? AND date<=? GROUP BY date",
            (start_text, end_date),
        )
    }
    mood_scores = {mood: len(moods) - index for index, mood in enumerate(moods)}

    result = []
    for offset in range(days):
        date = start + datetime.timedelta(days=offset)
        date_text = date.strftime("%Y/%m/%d")
        entry = daily.get(date_text, {})
        result.append({
            "date": date_text,
            "month": date.month,
            "day": date.day,
            "weekday": date.weekday(),
            "study": study.get(date_text, 0) or 0,
            "sat": entry.get("sat"),
            "mood": mood_scores.get(entry.get("mood")),
            "cal": calories.get(date_text, 0) or 0,
        })
    return result


def study_streak(end_date):
    """Count consecutive days with study time, ending on end_date."""
    rows = db.q(
        "SELECT DISTINCT date FROM study WHERE seconds>0 AND date<=? ORDER BY date DESC",
        (end_date,),
    )
    expected = _as_date(end_date)
    streak = 0
    for row in rows:
        recorded = _as_date(row["date"])
        if recorded != expected:
            break
        streak += 1
        expected -= datetime.timedelta(days=1)
    return streak


def summary(days, goal, streak):
    count = len(days)
    sat_values = [day["sat"] for day in days if day["sat"] is not None]
    mood_values = [day["mood"] for day in days if day["mood"] is not None]
    return {
        "study_avg": sum(day["study"] for day in days) / count if count else 0,
        "sat_avg": sum(sat_values) / len(sat_values) if sat_values else None,
        "mood_avg": sum(mood_values) / len(mood_values) if mood_values else None,
        "cal_avg": sum(day["cal"] for day in days) / count if count else None,
        "goal": goal,
        "study_streak": streak,
    }


def report_lines(values, goal, format_duration, week):
    """Build the brief Persian report shown below the charts."""
    calorie_average = values["cal_avg"]
    calorie_text = "—" if calorie_average is None else f"{calorie_average:.0f}"
    lines = [
        f"میانگین کالری روزانه: {calorie_text} از {goal}",
        f"میانگین زمان مطالعه: {format_duration(values['study_avg'])}",
        f"پیوستگی مطالعه: {values['study_streak']} روز",
    ]
    if values["sat_avg"] is not None:
        lines.append(f"میانگین رضایت: {values['sat_avg']:.1f} از ۱۰")
    if values["mood_avg"] is not None:
        lines.append(f"میانگین مود: {values['mood_avg']:.1f} از ۵")
    return lines
