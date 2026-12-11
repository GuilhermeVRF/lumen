from datetime import date

import pytest

from app.models import Frequency
from app.services.recurrence import Schedule, is_occurrence, next_occurrence, occurrences_between

YEAR_2027 = (date(2027, 1, 1), date(2027, 12, 31))


def _dates(schedule: Schedule, start: date = YEAR_2027[0], end: date = YEAR_2027[1]) -> list[date]:
    return [occurrence.date for occurrence in occurrences_between(schedule, start, end)]


def test_should_fall_on_last_day_of_short_months_and_come_back_to_31() -> None:
    schedule = Schedule(start=date(2027, 1, 31), frequency=Frequency.MONTHLY, count=4)

    assert _dates(schedule) == [
        date(2027, 1, 31),
        date(2027, 2, 28),
        date(2027, 3, 31),
        date(2027, 4, 30),
    ]


def test_should_handle_leap_day_yearly() -> None:
    schedule = Schedule(start=date(2028, 2, 29), frequency=Frequency.YEARLY)

    assert _dates(schedule, date(2028, 1, 1), date(2032, 12, 31)) == [
        date(2028, 2, 29),
        date(2029, 2, 28),
        date(2030, 2, 28),
        date(2031, 2, 28),
        date(2032, 2, 29),
    ]


def test_should_number_installments_and_stop_at_count() -> None:
    schedule = Schedule(start=date(2026, 9, 20), frequency=Frequency.MONTHLY, count=10)

    december = occurrences_between(schedule, date(2026, 12, 1), date(2026, 12, 31))
    after_end = occurrences_between(schedule, date(2027, 7, 1), date(2027, 12, 31))

    assert [(item.date, item.index) for item in december] == [(date(2026, 12, 20), 4)]
    assert after_end == []


def test_should_respect_interval_and_until() -> None:
    schedule = Schedule(
        start=date(2027, 1, 4),
        frequency=Frequency.WEEKLY,
        interval=2,
        until=date(2027, 2, 15),
    )

    assert _dates(schedule) == [
        date(2027, 1, 4),
        date(2027, 1, 18),
        date(2027, 2, 1),
        date(2027, 2, 15),
    ]


def test_should_happen_once() -> None:
    schedule = Schedule(start=date(2027, 3, 10), frequency=Frequency.ONCE)

    assert _dates(schedule) == [date(2027, 3, 10)]


@pytest.mark.parametrize(
    ("day", "expected"),
    [(date(2027, 2, 28), True), (date(2027, 2, 27), False)],
)
def test_should_recognize_occurrence_dates(day: date, expected: bool) -> None:
    schedule = Schedule(start=date(2027, 1, 31), frequency=Frequency.MONTHLY)

    assert is_occurrence(schedule, day) is expected


def test_should_find_next_occurrence_or_none_when_finished() -> None:
    monthly = Schedule(start=date(2026, 1, 15), frequency=Frequency.MONTHLY)
    finished = Schedule(start=date(2026, 1, 15), frequency=Frequency.MONTHLY, count=2)

    assert next_occurrence(monthly, date(2026, 12, 16)) == date(2027, 1, 15)
    assert next_occurrence(finished, date(2026, 12, 16)) is None
