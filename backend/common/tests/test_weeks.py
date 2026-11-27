from datetime import UTC, date, datetime

from common.weeks import is_in_rollover_window, local_now, week_start_of


def test_week_start_is_monday():
    assert week_start_of(date(2026, 12, 2)) == date(2026, 11, 30)  # Wednesday -> Monday
    assert week_start_of(date(2026, 11, 30)) == date(2026, 11, 30)  # Monday stays
    assert week_start_of(date(2026, 12, 6)) == date(2026, 11, 30)  # Sunday -> same week


def test_rollover_window_is_monday_midnight_to_4am_local():
    # 2026-11-30 is a Monday.
    assert is_in_rollover_window(datetime(2026, 11, 30, 0, 0))
    assert is_in_rollover_window(datetime(2026, 11, 30, 3, 59))
    assert not is_in_rollover_window(datetime(2026, 11, 30, 4, 0))
    assert not is_in_rollover_window(datetime(2026, 11, 29, 23, 59))  # Sunday night


def test_same_moment_is_inside_the_window_in_one_timezone_but_not_another():
    moment = datetime(2026, 11, 30, 6, 30, tzinfo=UTC)  # 01:30 in New York, 22:30 Sun in LA
    assert is_in_rollover_window(local_now("America/New_York", moment))
    assert not is_in_rollover_window(local_now("America/Los_Angeles", moment))
