"""Occurrence dates of planned entries (never stored: computed from the rule)."""

import calendar
import datetime
from collections.abc import Iterator
from dataclasses import dataclass

from app.models import Frequency

# Safety net against absurd rules (a weekly entry starting in 1900).
MAX_STEPS = 20_000


@dataclass(frozen=True)
class Schedule:
    """The recurrence fields of a planned entry."""

    start: datetime.date
    frequency: Frequency
    interval: int = 1
    count: int | None = None
    until: datetime.date | None = None


@dataclass(frozen=True)
class Occurrence:
    """One due date; ``index`` starts at 1 ("parcela 4 de 10")."""

    date: datetime.date
    index: int


def occurrences_between(
    schedule: Schedule,
    window_start: datetime.date,
    window_end: datetime.date,
) -> list[Occurrence]:
    """Every occurrence inside ``[window_start, window_end]``.

    Monthly and yearly dates are always computed from the start date, so an entry on
    the 31st falls on the last day of shorter months and returns to the 31st afterwards.
    """
    return [
        occurrence
        for occurrence in _iterate(schedule, window_end)
        if occurrence.date >= window_start
    ]


def is_occurrence(schedule: Schedule, day: datetime.date) -> bool:
    """Whether ``day`` is one of the schedule's due dates."""
    return any(occurrence.date == day for occurrence in occurrences_between(schedule, day, day))


def next_occurrence(schedule: Schedule, today: datetime.date) -> datetime.date | None:
    """The first due date on or after ``today`` (``None`` when the series ended)."""
    for occurrence in _iterate(schedule, datetime.date.max):
        if occurrence.date >= today:
            return occurrence.date
    return None


def _iterate(schedule: Schedule, window_end: datetime.date) -> Iterator[Occurrence]:
    for step in range(MAX_STEPS):
        if schedule.frequency == Frequency.ONCE and step > 0:
            return
        if schedule.count is not None and step >= schedule.count:
            return
        day = _nth_date(schedule, step)
        if day is None or day > window_end:
            return
        if schedule.until is not None and day > schedule.until:
            return
        yield Occurrence(date=day, index=step + 1)


def _nth_date(schedule: Schedule, step: int) -> datetime.date | None:
    offset = step * schedule.interval
    try:
        if schedule.frequency == Frequency.WEEKLY:
            return schedule.start + datetime.timedelta(weeks=offset)
        if schedule.frequency == Frequency.MONTHLY:
            return _add_months(schedule.start, offset)
        if schedule.frequency == Frequency.YEARLY:
            return _add_months(schedule.start, 12 * offset)
    except (OverflowError, ValueError):
        return None
    return schedule.start


def _add_months(start: datetime.date, months: int) -> datetime.date:
    years, month_index = divmod(start.month - 1 + months, 12)
    year = start.year + years
    month = month_index + 1
    last_day = calendar.monthrange(year, month)[1]
    return datetime.date(year, month, min(start.day, last_day))
