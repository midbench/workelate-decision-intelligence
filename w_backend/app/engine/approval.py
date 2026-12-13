"""Approval engine — policy limits, sign-offs, VP chat instruction/pause."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..loader import Dataset
from ..timeutil import available, parse_ts
from .access import same_org_room


def resolve_approval(
    data: Dataset,
    *,
    org: str,
    room: str,
    task_id: str,
    quote_id: str | None,
    bps: int | None,
    year_one: int | None,
    as_of: datetime,
) -> dict[str, Any]:
    policy = _latest_policy(data, org=org, room=room, as_of=as_of)
    if policy is None:
        return {
            "instruction": None,
            "paused": False,
            "policy": None,
            "vp": None,
            "finance": None,
            "over_limit": False,
            "cleared": False,
        }

    over_limit = False
    if bps is not None and year_one is not None:
        over_limit = bps > policy["max_bps"] or year_one > policy["year_one_limit"]

    vp_vote = None
    finance_vote = None
    if quote_id is not None:
        vp_vote = _latest_signoff(
            data,
            org=org,
            room=room,
            quote_id=quote_id,
            officer=policy["vp"],
            as_of=as_of,
        )
        finance_vote = _latest_signoff(
            data,
            org=org,
            room=room,
            quote_id=quote_id,
            officer=policy["finance"],
            as_of=as_of,
        )

    instruction, paused = _vp_instruction(
        data,
        org=org,
        room=room,
        task_id=task_id,
        vp_id=policy["vp"],
        as_of=as_of,
    )

    cleared = False
    if quote_id is not None and vp_vote is not None and finance_vote is not None:
        finance_ok = finance_vote.get("decision") == "cleared"
        vp_decision = vp_vote.get("decision")
        if over_limit:
            vp_ok = vp_decision == "exception"
        else:
            vp_ok = vp_decision in ("approved", "exception")
        cleared = bool(finance_ok and vp_ok)

    return {
        "instruction": instruction,
        "paused": paused,
        "policy": policy["id"],
        "vp": None if vp_vote is None else vp_vote["id"],
        "finance": None if finance_vote is None else finance_vote["id"],
        "over_limit": over_limit,
        "cleared": cleared,
    }


def _latest_policy(
    data: Dataset,
    *,
    org: str,
    room: str,
    as_of: datetime,
) -> dict[str, Any] | None:
    matched = [
        row
        for row in data.room_rows("policy", org, room)
        if same_org_room(row, org, room) and available(parse_ts(row["at"]), as_of)
    ]
    if not matched:
        return None
    return max(matched, key=lambda r: (parse_ts(r["at"]), r["id"]))


def _latest_signoff(
    data: Dataset,
    *,
    org: str,
    room: str,
    quote_id: str,
    officer: str,
    as_of: datetime,
) -> dict[str, Any] | None:
    matched = [
        row
        for row in data.room_rows("signoffs", org, room)
        if same_org_room(row, org, room)
        and row.get("quote") == quote_id
        and row.get("by") == officer
        and available(parse_ts(row["at"]), as_of)
    ]
    if not matched:
        return None
    return max(matched, key=lambda r: (parse_ts(r["at"]), r["id"]))


def _vp_instruction(
    data: Dataset,
    *,
    org: str,
    room: str,
    task_id: str,
    vp_id: str,
    as_of: datetime,
) -> tuple[str | None, bool]:
    matched = [
        row
        for row in data.room_rows("chat", org, room)
        if same_org_room(row, org, room)
        and row.get("link") == task_id
        and row.get("writer") == vp_id
        and available(parse_ts(row["at"]), as_of)
    ]
    if not matched:
        return None, False
    latest = max(matched, key=lambda r: (parse_ts(r["at"]), r["id"]))
    text = latest.get("text") or ""
    paused = text.startswith("Pause supplier contact")
    return latest["id"], paused
