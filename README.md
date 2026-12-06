# Planner — پلنر من

A Persian (RTL) desktop planner for daily life, built with Python and CustomTkinter.
Tasks, a weekly schedule, study sessions, diet and water tracking, mood journaling and stats — all in one window, with the Jalali (Shamsi) calendar.

یک برنامه‌ی برنامه‌ریزی روزانه‌ی فارسی برای دسکتاپ: کارها، برنامه‌ی هفتگی، مطالعه، رژیم غذایی، حال‌وهوا و آمار.

## Features

| Tab | What it does |
|---|---|
| **Today** | Dashboard of the day: tasks, schedule, mood and satisfaction, study timer, water and meals |
| **Tasks** | Quick add, edit, filter and group by date; tags (work, university, personal) |
| **Schedule** | Weekly timetable of classes and working hours, with time checks |
| **Study** | Focus timer (25 min focus + 5 min break) and a log of study sessions |
| **Diet** | Calorie counter grouped by meal and a weekly diet plan |
| **Stats** | 7-day and 30-day charts of your progress |

## Requirements

- Python 3.10+ (developed on 3.12)
- Windows (macOS and Linux are untested)

## Getting started

```bash
git clone https://github.com/morph-x/planner.git
cd planner
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Data

All data is stored locally in a SQLite database:

- Windows: `%APPDATA%\Planner\planner.db`
- macOS / Linux: `~/.local/share/Planner/planner.db`

Nothing is sent over the network.

## Project structure

```
main.py          App window and sidebar navigation
db.py            SQLite storage
theme.py         Colors and fonts
widgets.py       Shared UI components
charts.py        Chart drawing
stats.py         Statistics calculations
icons.py         Sidebar icons
utils.py         Jalali dates and helpers
constants.py     App texts and settings
tabs/            One file per page (today, tasks, schedule, study, diet, stats)
fonts/           Vazirmatn font (SIL Open Font License)
docs/            Design mockup (open in a browser)
```

## Credits

- Font: [Vazirmatn](https://github.com/rastikerdar/vazirmatn) by Saber Rastikerdar — SIL Open Font License 1.1 (`fonts/OFL.txt`)
- UI: [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter)
- Jalali calendar: [jdatetime](https://github.com/slashmili/python-jalali)
