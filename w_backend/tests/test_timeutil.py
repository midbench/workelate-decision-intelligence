"""Timestamp parse/format behaviour and bounded memoization."""

from __future__ import annotations

from datetime import timedelta

import pytest

from app.timeutil import (
    available,
    before_exclusive_end,
    clear_timestamp_caches,
    parse_ts,
    to_ist_minute,
)


@pytest.fixture(autouse=True)
def _clear_caches():
    clear_timestamp_caches()
    yield
    clear_timestamp_caches()


def test_parse_ts_honours_offset():
    utc = parse_ts("2026-12-14T10:50+00:00")
    ist = parse_ts("2026-12-14T16:20+05:30")
    assert utc == ist
    assert utc.utcoffset() == timedelta(0)
    assert ist.utcoffset() == timedelta(hours=5, minutes=30)


def test_parse_ts_distinct_strings_are_distinct_keys_same_instant():
    a = parse_ts("2026-12-14T10:00+00:00")
    b = parse_ts("2026-12-14T10:00:00+00:00")
    assert a == b
    # Both forms must remain valid; memoization must not collapse keys incorrectly.
    assert parse_ts("2026-12-14T10:00+00:00") is parse_ts("2026-12-14T10:00+00:00")


def test_parse_ts_memoizes_identical_strings():
    clear_timestamp_caches()
    first = parse_ts("2026-12-14T16:12+05:30")
    second = parse_ts("2026-12-14T16:12+05:30")
    assert first is second
    info = parse_ts.cache_info()
    assert info.hits >= 1
    assert info.misses >= 1


def test_parse_ts_invalid_raises_and_is_not_cached():
    clear_timestamp_caches()
    with pytest.raises(ValueError):
        parse_ts("not-a-timestamp")
    with pytest.raises(ValueError):
        parse_ts("not-a-timestamp")
    # Failed lookups must not occupy successful-entry cache.
    assert parse_ts.cache_info().currsize == 0


def test_to_ist_minute_formats_and_truncates():
    ts = parse_ts("2026-12-14T10:50:37.123456+00:00")
    assert to_ist_minute(ts) == "2026-12-14T16:20+05:30"


def test_to_ist_minute_preserves_already_ist():
    ts = parse_ts("2026-12-14T16:12+05:30")
    assert to_ist_minute(ts) == "2026-12-14T16:12+05:30"


def test_to_ist_minute_memoizes_equal_instants():
    clear_timestamp_caches()
    a = parse_ts("2026-12-14T10:50+00:00")
    b = parse_ts("2026-12-14T16:20+05:30")
    assert a == b
    s1 = to_ist_minute(a)
    s2 = to_ist_minute(b)
    assert s1 == s2 == "2026-12-14T16:20+05:30"
    # Equal aware datetimes share cache entry via datetime hash/eq.
    info = to_ist_minute.cache_info()
    assert info.hits >= 1


def test_available_and_exclusive_end_unchanged():
    as_of = parse_ts("2026-12-14T16:20+05:30")
    assert available(parse_ts("2026-12-14T16:20+05:30"), as_of) is True
    assert available(parse_ts("2026-12-14T16:21+05:30"), as_of) is False
    end = parse_ts("2026-12-14T17:00+05:30")
    assert before_exclusive_end(parse_ts("2026-12-14T16:59+05:30"), end) is True
    assert before_exclusive_end(end, end) is False

