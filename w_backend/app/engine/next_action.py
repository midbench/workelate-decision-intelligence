"""Next-action and reminder engine (GUIDE.md ordered decision table)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from ..loader import Dataset
from ..timeutil import available, before_exclusive_end, parse_ts, to_ist_minute
from .access import same_org_room


def resolve_next(
    data: Dataset,
    *,
    org: str,
    room: str,
    task: dict[str, Any],
    cutoff: str,
    followup: dict[str, Any],
    approval: dict[str, Any],
    as_of: datetime,
) -> dict[str, Any]:
    receipt = followup.get("receipt")
    cutoff_dt = parse_ts(cutoff)
    expired = not before_exclusive_end(as_of, cutoff_dt)

    if receipt is not None:
        action = "closed"
    elif expired:
        action = "escalate"
    elif approval.get("paused"):
        action = "pause_contact"
    elif approval.get("cleared"):
        action = "review_price"
    else:
        action = "request_hold"

    reminder, ring, ledger = _reminder_decision(
        data,
        org=org,
        room=room,
        task=task,
        owner_id=followup["owner"],
        has_receipt=receipt is not None,
        expired=expired,
        as_of=as_of,
    )

    return {
        "action": action,
        "reminder": reminder,
        "ring": ring,
        "ledger": ledger,
    }


def _reminder_decision(
    data: Dataset,
    *,
    org: str,
    room: str,
    task: dict[str, Any],
    owner_id: str,
    has_receipt: bool,
    expired: bool,
    as_of: datetime,
) -> tuple[str, str | None, str | None]:
    matched = [
        row
        for row in data.room_rows("reminders", org, room)
        if same_org_room(row, org, room)
        and row.get("task") == task["id"]
        and available(parse_ts(row["at"]), as_of)
    ]
    ledger_row = None
    if matched:
        ledger_row = max(matched, key=lambda r: (parse_ts(r["at"]), r["id"]))
    ledger = None if ledger_row is None else ledger_row["id"]
    live = ledger_row if ledger_row is not None and ledger_row.get("status") == "open" else None

    if has_receipt or expired:
        if live is not None:
            return "cancel", None, ledger
        return "none", None, ledger

    due_dt = parse_ts(task["due"])
    target_ring_dt = due_dt - timedelta(minutes=15)
    ring = to_ist_minute(target_ring_dt)

    if live is None:
        return "create", ring, ledger

    live_owner = live.get("owner")
    live_due = to_ist_minute(parse_ts(live["due"]))
    if live_owner == owner_id and live_due == ring:
        return "keep", ring, ledger
    return "replace", ring, ledger
