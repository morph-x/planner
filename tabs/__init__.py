"""فهرست تب‌ها به ترتیب نمایش. تب جدید: یک فایل در این پوشه + یک خط اینجا."""
from .today import TodayTab
from .tasks import TasksTab
from .schedule import ScheduleTab
from .study import StudyTab
from .diet import DietTab
from .stats_tab import StatsTab
from .planner_tab import AIPlannerTab

TAB_CLASSES = [TodayTab, TasksTab, ScheduleTab, StudyTab, DietTab, StatsTab, AIPlannerTab]
