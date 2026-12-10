"""Post time-window rules (FR-07, WBS-4.2 / WBS-4.4), without HTTP or database."""

from datetime import date, datetime, time

import pytest

from app.activities import service
from app.activities.service import ActivityError, validate_window

TODAY = date(2026, 12, 4)
NOW = datetime(2026, 12, 4, 15, 30, tzinfo=service.ISTANBUL)


def code_of(planned_date, start, end, now=NOW):
    with pytest.raises(ActivityError) as exc:
        validate_window(planned_date, start, end, now)
    return exc.value.code


def test_valid_window_today_is_accepted():
    validate_window(TODAY, time(16, 0), time(18, 0), NOW)


def test_window_starting_right_now_is_accepted():
    validate_window(TODAY, time(15, 30), time(16, 0), NOW)


def test_window_on_a_later_day_is_accepted():
    validate_window(date(2026, 12, 5), time(8, 0), time(9, 0), NOW)


def test_latest_end_is_2359():
    validate_window(date(2026, 12, 5), time(22, 0), time(23, 59), NOW)


def test_date_in_the_past_is_rejected():
    assert code_of(date(2026, 12, 3), time(19, 0), time(20, 0)) == "PAST_WINDOW"


def test_window_that_already_ended_is_rejected():
    assert code_of(TODAY, time(9, 0), time(10, 0)) == "PAST_WINDOW"


def test_start_in_the_past_is_rejected_even_if_end_is_later():
    assert code_of(TODAY, time(14, 0), time(18, 0)) == "START_IN_PAST"


def test_end_equal_to_start_is_rejected():
    assert code_of(TODAY, time(17, 0), time(17, 0)) == "INVALID_WINDOW"


def test_end_before_start_is_rejected():
    assert code_of(TODAY, time(19, 0), time(18, 0)) == "INVALID_WINDOW"


@pytest.mark.parametrize(("start", "end"), [(time(22, 0), time(1, 0)), (time(23, 0), time(0, 30))])
def test_window_crossing_midnight_is_rejected_with_its_own_code(start, end):
    assert code_of(date(2026, 12, 5), start, end) == "CROSSES_MIDNIGHT"


def test_seconds_are_ignored_for_the_start_check():
    validate_window(TODAY, time(15, 30, 45), time(16, 0), NOW.replace(second=50))


def test_error_message_explains_the_problem():
    with pytest.raises(ActivityError) as exc:
        validate_window(TODAY, time(22, 0), time(1, 0), NOW)
    assert "23:59" in exc.value.message
    assert exc.value.status_code == 422


def test_overlap_detection():
    assert service.windows_overlap(time(10, 0), time(12, 0), time(11, 0), time(13, 0))
    assert service.windows_overlap(time(10, 0), time(14, 0), time(11, 0), time(12, 0))
    # Touching windows (12:00 end, 12:00 start) do not overlap.
    assert not service.windows_overlap(time(10, 0), time(12, 0), time(12, 0), time(13, 0))
    assert not service.windows_overlap(time(10, 0), time(11, 0), time(15, 0), time(16, 0))


def test_window_ending_at_2359_is_accepted():
    validate_window(TODAY, time(22, 0), time(23, 59), NOW)


@pytest.mark.parametrize(
    ("start", "end", "code"),
    [
        (time(22, 0), time(1, 0), "CROSSES_MIDNIGHT"),
        (time(23, 0), time(0, 0), "CROSSES_MIDNIGHT"),
        (time(23, 59), time(23, 59), "INVALID_WINDOW"),
    ],
)
def test_windows_that_cannot_end_by_2359_are_rejected(start, end, code):
    assert code_of(TODAY, start, end) == code
