"""Days, weeks and timezones.

Rules (see ARCHITECTURE.md, "Time and the weekly rollover"):
- Every timestamp is stored in UTC.
- "Today" and "this week" are always the user's LOCAL day and week (user.timezone).
- Weeks run Monday to Sunday. A week is identified by the date of its Monday (`week_start`).
- The weekly update (UC5) runs only inside the rollover window: Monday 00:00-04:00 local time.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, available_timezones

from django.utils import timezone

ROLLOVER_WEEKDAY = 0  # Monday
ROLLOVER_START_HOUR = 0  # 00:00 local
ROLLOVER_END_HOUR = 4  # until 04:00 local (exclusive)


def is_valid_timezone(name: str) -> bool:
    return name in available_timezones()


def week_start_of(day: date) -> date:
    """The Monday of the week containing `day`."""
    return day - timedelta(days=day.weekday())


def local_now(tz_name: str, now: datetime | None = None) -> datetime:
    """The current time in the given IANA timezone (e.g. "America/New_York")."""
    return (now or timezone.now()).astimezone(ZoneInfo(tz_name))


def local_today(tz_name: str, now: datetime | None = None) -> date:
    return local_now(tz_name, now).date()


def is_in_rollover_window(local_dt: datetime) -> bool:
    """True during Monday 00:00-03:59 in the user's own timezone."""
    return (
        local_dt.weekday() == ROLLOVER_WEEKDAY
        and ROLLOVER_START_HOUR <= local_dt.hour < ROLLOVER_END_HOUR
    )
