"""Room access and organisation isolation (GUIDE.md — Who can ask?)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..timeutil import available, parse_ts


def has_grant(
    rows: list[dict[str, Any]],
    *,
    org: str,
    room: str,
    viewer: str,
    as_of: datetime,
) -> bool:
    access = resolve_access(
        rows, org=org, room=room, viewer=viewer, as_of=as_of
    )
    return bool(access.get("granted"))


def resolve_access(
    rows: list[dict[str, Any]],
    *,
    org: str,
    room: str,
    viewer: str,
    as_of: datetime,
) -> dict[str, Any]:
    """
    Latest access row for org/room/viewer at as_of.

    Returns granted/state/accessId without inventing records. When no row is
    available, granted is False and state is \"unavailable\".
    """
    matched = [
        row
        for row in rows
        if row.get("org") == org
        and row.get("room") == room
        and row.get("viewer") == viewer
        and available(parse_ts(row["at"]), as_of)
    ]
    if not matched:
        return {
            "granted": False,
            "state": "unavailable",
            "accessId": None,
            "at": None,
        }
    latest = max(matched, key=lambda r: (parse_ts(r["at"]), r["id"]))
    state = latest.get("state")
    return {
        "granted": state == "grant",
        "state": state if isinstance(state, str) else "unavailable",
        "accessId": latest.get("id"),
        "at": latest.get("at"),
    }


def same_org_room(row: dict[str, Any], org: str, room: str) -> bool:
    return row.get("org") == org and row.get("room") == room
