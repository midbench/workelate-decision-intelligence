"""Timestamp parsing and India-time formatting per GUIDE.md."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

IST = timezone(timedelta(hours=5, minutes=30))


def parse_ts(value: str) -> datetime:
    """Parse an ISO-8601 timestamp, honouring its offset."""
    return datetime.fromisoformat(value)


def available(ts: datetime, as_of: datetime) -> bool:
    """Start times are inclusive."""
    return ts <= as_of


def before_exclusive_end(ts: datetime, end: datetime) -> bool:
    """End times, revocations and the booking cut-off are exclusive."""
    return ts < end


def to_ist_minute(ts: datetime) -> str:
    """Output times in India time to the minute, e.g. 2026-12-14T13:45+05:30."""
    local = ts.astimezone(IST).replace(second=0, microsecond=0)
    return local.strftime("%Y-%m-%dT%H:%M+05:30")


def round_half_away_from_zero(value: float | Decimal) -> int:
    """Round to nearest integer; halves away from zero (GUIDE.md)."""
    return int(Decimal(str(value)).to_integral_value(rounding=ROUND_HALF_UP))
