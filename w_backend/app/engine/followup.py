"""Follow-up engine — owner/handoff, HOLD receipt, reservation state."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..loader import Dataset
from ..parse_text import AgreementTerms
from ..timeutil import available, before_exclusive_end, parse_ts, to_ist_minute
from .access import same_org_room


def resolve_followup(
    data: Dataset,
    *,
    org: str,
    room: str,
    task: dict[str, Any],
    terms: AgreementTerms,
    as_of: datetime,
) -> dict[str, Any]:
    owner_id, handoff_id = owner_as_of(data, org=org, room=room, task=task, as_of=as_of)
    due_dt = parse_ts(task["due"])
    cutoff_dt = parse_ts(terms.cutoff)

    receipt = _first_receipt(
        data,
        org=org,
        room=room,
        task=task,
        terms=terms,
        as_of=as_of,
    )

    if receipt is not None:
        receipt_at = parse_ts(receipt["at"])
        # kept if delivered by the promised time, late if afterwards.
        state = "kept" if receipt_at <= due_dt else "late"
        receipt_id = receipt["id"]
    else:
        receipt_id = None
        # open through the due time, then overdue, then expired at cut-off.
        if not before_exclusive_end(as_of, cutoff_dt):
            state = "expired"
        elif as_of <= due_dt:
            state = "open"
        else:
            state = "overdue"

    return {
        "owner": owner_id,
        "handoff": handoff_id,
        "due": to_ist_minute(due_dt),
        "state": state,
        "receipt": receipt_id,
    }


def owner_as_of(
    data: Dataset,
    *,
    org: str,
    room: str,
    task: dict[str, Any],
    as_of: datetime,
) -> tuple[str, str | None]:
    accepted = [
        row
        for row in data.room_rows("handoffs", org, room)
        if same_org_room(row, org, room)
        and row.get("task") == task["id"]
        and row.get("status") == "accepted"
        and available(parse_ts(row["at"]), as_of)
    ]
    if not accepted:
        return task["owner"], None
    latest = max(accepted, key=lambda r: (parse_ts(r["at"]), r["id"]))
    return latest["to"], latest["id"]


def _first_receipt(
    data: Dataset,
    *,
    org: str,
    room: str,
    task: dict[str, Any],
    terms: AgreementTerms,
    as_of: datetime,
) -> dict[str, Any] | None:
    """
    Delivered mail from then-owner or lead to agreement desk, from task creation
    until strictly before cut-off. Body must start with 'HOLD <exact lot> / '.
    First qualifying delivery wins.
    """
    task_created = parse_ts(task["at"])
    cutoff_dt = parse_ts(terms.cutoff)
    prefix = f"HOLD {terms.lot} / "

    candidates: list[dict[str, Any]] = []
    for mail in data.room_rows("mail", org, room):
        if not same_org_room(mail, org, room):
            continue
        if mail.get("delivery") != "delivered":
            continue
        mail_at = parse_ts(mail["at"])
        if not available(mail_at, as_of):
            continue
        if mail_at < task_created:
            continue
        if not before_exclusive_end(mail_at, cutoff_dt):
            continue
        if mail.get("to") != terms.desk:
            continue
        body = mail.get("body") or ""
        if not body.startswith(prefix):
            continue
        if not _sender_is_owner_or_lead(data, org=org, room=room, task=task, mail=mail):
            continue
        candidates.append(mail)

    if not candidates:
        return None
    return min(candidates, key=lambda m: (parse_ts(m["at"]), m["id"]))


def _sender_is_owner_or_lead(
    data: Dataset,
    *,
    org: str,
    room: str,
    task: dict[str, Any],
    mail: dict[str, Any],
) -> bool:
    sender = (mail.get("sender") or "").lower()
    staff = data.staff_by_email.get((org, sender))
    if staff is None:
        return False
    then_owner, _ = owner_as_of(
        data,
        org=org,
        room=room,
        task=task,
        as_of=parse_ts(mail["at"]),
    )
    if staff["id"] == then_owner:
        return True
    return staff.get("role") == "lead"
