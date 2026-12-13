"""Timestamp parsing and India-time formatting per GUIDE.md."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache

IST = timezone(timedelta(hours=5, minutes=30))

# Bounded pure-function memoization only. Keys are immutable inputs
# (ISO string / datetime). Never cache as_of-dependent decision results.
_PARSE_TS_CACHE_SIZE = 16384
_TO_IST_MINUTE_CACHE_SIZE = 8192


@lru_cache(maxsize=_PARSE_TS_CACHE_SIZE)
def parse_ts(value: str) -> datetime:
    """Parse an ISO-8601 timestamp, honouring its offset.

    Memoized by the original input string. Distinct string forms are distinct
    keys (e.g. with/without explicit seconds). Exceptions are not cached.
    Returned datetimes are immutable.
    """
    return datetime.fromisoformat(value)


@lru_cache(maxsize=_TO_IST_MINUTE_CACHE_SIZE)
def to_ist_minute(ts: datetime) -> str:
    """Output times in India time to the minute, e.g. 2026-12-14T13:45+05:30.

    Memoized by the datetime value (hash/eq use the UTC instant for aware
    values). Does not depend on checkpoint or as_of.
    """
    local = ts.astimezone(IST).replace(second=0, microsecond=0)
    return local.strftime("%Y-%m-%dT%H:%M+05:30")


def available(ts: datetime, as_of: datetime) -> bool:
    """Start times are inclusive."""
    return ts <= as_of


def before_exclusive_end(ts: datetime, end: datetime) -> bool:
    """End times, revocations and the booking cut-off are exclusive."""
    return ts < end


def round_half_away_from_zero(value: float | Decimal) -> int:
    """Round to nearest integer; halves away from zero (GUIDE.md)."""
    return int(Decimal(str(value)).to_integral_value(rounding=ROUND_HALF_UP))


def clear_timestamp_caches() -> None:
    """Test helper — drop memoized parse/format entries."""
    parse_ts.cache_clear()
    to_ist_minute.cache_clear()
