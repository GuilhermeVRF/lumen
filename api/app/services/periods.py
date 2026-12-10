import calendar
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Period:
    """An inclusive date range."""

    start: date
    end: date

    def days(self) -> list[date]:
        """Every date in the period, in order."""
        return [
            self.start + timedelta(days=offset)
            for offset in range((self.end - self.start).days + 1)
        ]


def parse_month(month_key: str) -> date:
    """Turn ``YYYY-MM`` into the first day of that month.

    Raises:
        ValueError: If ``month_key`` is not a valid ``YYYY-MM`` string.
    """
    try:
        year_text, month_text = month_key.split("-")
        return date(int(year_text), int(month_text), 1)
    except ValueError as error:
        raise ValueError(f"invalid month {month_key!r}, expected YYYY-MM") from error


def month_period(first_day: date) -> Period:
    """The whole calendar month that starts on ``first_day``."""
    last_day = calendar.monthrange(first_day.year, first_day.month)[1]
    return Period(first_day, first_day.replace(day=last_day))


def previous_month(first_day: date) -> date:
    """First day of the month before ``first_day``."""
    return (first_day - timedelta(days=1)).replace(day=1)


def clamp_to_day(period: Period, day: int) -> Period:
    """The start of ``period`` up to ``day`` of its month (or its last day if shorter)."""
    return Period(period.start, period.start.replace(day=min(day, period.end.day)))
