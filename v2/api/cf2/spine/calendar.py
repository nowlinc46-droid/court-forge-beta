"""Authoritative deterministic court-day rollover for the TX civil spine."""
from __future__ import annotations

from datetime import date, timedelta


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    delta = (weekday - first.weekday()) % 7
    return first + timedelta(days=delta + (n - 1) * 7)


def _last_weekday(year: int, month: int, weekday: int) -> date:
    next_month = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    last = next_month - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _observed_fixed(year: int, month: int, day: int) -> date:
    value = date(year, month, day)
    if value.weekday() == 5:
        return value - timedelta(days=1)
    if value.weekday() == 6:
        return value + timedelta(days=1)
    return value


def federal_court_holidays(year: int) -> dict[date, str]:
    return {
        _observed_fixed(year, 1, 1): "New Year's Day",
        _nth_weekday(year, 1, 0, 3): "Martin Luther King Jr. Day",
        _nth_weekday(year, 2, 0, 3): "Presidents' Day",
        _last_weekday(year, 5, 0): "Memorial Day",
        _observed_fixed(year, 6, 19): "Juneteenth",
        _observed_fixed(year, 7, 4): "Independence Day",
        _nth_weekday(year, 9, 0, 1): "Labor Day",
        _observed_fixed(year, 11, 11): "Veterans Day",
        _nth_weekday(year, 11, 3, 4): "Thanksgiving Day",
        _observed_fixed(year, 12, 25): "Christmas Day",
    }


def roll_non_court_day(value: date) -> tuple[date, bool, str]:
    """Roll a weekend or listed holiday to the next open court day."""
    current = value
    rolled = False
    reasons: list[str] = []
    holidays: dict[int, dict[date, str]] = {}
    for _ in range(10):
        year_holidays = holidays.setdefault(current.year, federal_court_holidays(current.year))
        if current.weekday() in (5, 6):
            rolled = True
            if "weekend" not in reasons:
                reasons.append("weekend")
            current += timedelta(days=1)
        elif current in year_holidays:
            rolled = True
            reasons.append(year_holidays[current])
            current += timedelta(days=1)
        else:
            break
    note = f" ({'/'.join(reasons)}→next court day)" if rolled else ""
    return current, rolled, note
