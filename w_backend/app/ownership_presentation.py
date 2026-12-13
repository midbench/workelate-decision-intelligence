"""Presentation helpers for Point 04 ownership evidence.

Uses the deterministic `owner_as_of` engine helper without changing its rules.
Does not invent handoff senders — corpus rows only have `to`; the static task
owner is shown as the originating owner for display.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .engine.access import same_org_room
from .engine.followup import owner_as_of
from .loader import Dataset
from .timeutil import available, parse_ts, to_ist_minute

HANDOFF_NULL_MEANS = (
    "No accepted handoff was effective at or before this checkpoint; "
    "the static task owner remains responsible. "
    "This does not mean handoff records are absent from the corpus."
)


def _staff_name(data: Dataset, staff_id: str | None) -> str | None:
    if not staff_id:
        return None
    row = data.staff_by_id.get(staff_id)
    if row is None:
        return staff_id
    return row.get("name") or staff_id


def _staff_label(data: Dataset, staff_id: str | None) -> str | None:
    if not staff_id:
        return None
    name = _staff_name(data, staff_id)
    row = data.staff_by_id.get(staff_id)
    role = None if row is None else row.get("role")
    if name and role:
        return f"{name} ({role})"
    return name


def task_handoffs_as_of(
    data: Dataset,
    *,
    org: str,
    room: str,
    task_id: str,
    as_of: datetime,
) -> list[dict[str, Any]]:
    """Handoff rows for this task that are available at as_of (proposed + accepted)."""
    rows: list[dict[str, Any]] = []
    for row in data.handoffs:
        if not same_org_room(row, org, room):
            continue
        if row.get("task") != task_id:
            continue
        if not available(parse_ts(row["at"]), as_of):
            continue
        rows.append(row)
    rows.sort(key=lambda r: (parse_ts(r["at"]), r["id"]))
    return rows


def handoff_evidence_entry(
    data: Dataset,
    row: dict[str, Any],
    *,
    static_owner_id: str | None,
) -> dict[str, Any]:
    """Map a handoff JSONL row into an Evidence Explorer record."""
    to_id = row.get("to")
    status = row.get("status") or "unknown"
    origin_name = _staff_name(data, static_owner_id) or "Task owner"
    recipient_name = _staff_name(data, to_id) or (to_id or "Unknown")
    title = f"Handoff · {status}"
    summary = (
        f"Status: {status}. Originating task owner: {origin_name} ({static_owner_id}). "
        f"Recipient: {recipient_name} ({to_id}). "
        f"Task: {row.get('task')}. Source ID: {row.get('id')}."
    )
    record_status = {
        "accepted": "verified",
        "proposed": "pending",
    }.get(status, "active")
    return {
        "id": row["id"],
        "sourceId": row["id"],
        "category": "handoffs",
        "title": title,
        "timestamp": row["at"],
        "sender": origin_name,
        "status": record_status,
        "summary": summary,
        "handoffStatus": status,
        "recipientId": to_id,
        "recipientName": recipient_name,
        "taskId": row.get("task"),
    }


def build_ownership_snapshot(
    data: Dataset,
    *,
    org: str,
    room: str,
    task: dict[str, Any],
    followup: dict[str, Any] | None,
    as_of: datetime,
) -> dict[str, Any]:
    """
    Citeable ownership facts for Decision Trace + Chief AI.

    Effective owner / accepted handoff IDs always come from engine followup
    (or owner_as_of when followup is missing) — never recalculated differently.
    """
    task_id = task["id"]
    static_owner_id = task.get("owner")
    followup = followup or {}

    effective_owner_id = followup.get("owner")
    accepted_handoff_id = followup.get("handoff")
    if effective_owner_id is None:
        effective_owner_id, accepted_handoff_id = owner_as_of(
            data, org=org, room=room, task=task, as_of=as_of
        )

    visible = task_handoffs_as_of(
        data, org=org, room=room, task_id=task_id, as_of=as_of
    )
    proposed: list[dict[str, Any]] = []
    accepted: list[dict[str, Any]] = []
    for row in visible:
        entry = {
            "id": row["id"],
            "status": row.get("status"),
            "at": row["at"],
            "atIst": to_ist_minute(parse_ts(row["at"])),
            "to": row.get("to"),
            "toName": _staff_name(data, row.get("to")),
            "fromOwnerId": static_owner_id,
            "fromOwnerName": _staff_name(data, static_owner_id),
            "taskId": task_id,
        }
        if row.get("status") == "proposed":
            proposed.append(entry)
        elif row.get("status") == "accepted":
            accepted.append(entry)

    owner_at_emails = _owner_at_relevant_emails(
        data,
        org=org,
        room=room,
        task=task,
        as_of=as_of,
    )

    return {
        "taskId": task_id,
        "staticOwnerId": static_owner_id,
        "staticOwnerName": _staff_name(data, static_owner_id),
        "staticOwnerLabel": _staff_label(data, static_owner_id),
        "effectiveOwnerId": effective_owner_id,
        "effectiveOwnerName": _staff_name(data, effective_owner_id),
        "effectiveOwnerLabel": _staff_label(data, effective_owner_id),
        "handoffId": accepted_handoff_id,
        "ownershipAsOf": to_ist_minute(as_of),
        "handoffNullMeans": HANDOFF_NULL_MEANS,
        "proposedHandoffs": proposed,
        "acceptedHandoffs": accepted,
        "pendingProposals": proposed,
        "ownerAtEmails": owner_at_emails,
        "sourceIds": sorted(
            {
                sid
                for sid in (
                    [task_id, static_owner_id, effective_owner_id, accepted_handoff_id]
                    + [p["id"] for p in proposed]
                    + [a["id"] for a in accepted]
                    + [e.get("mailId") for e in owner_at_emails]
                )
                if isinstance(sid, str) and sid
            }
        ),
    }


def _owner_at_relevant_emails(
    data: Dataset,
    *,
    org: str,
    room: str,
    task: dict[str, Any],
    as_of: datetime,
) -> list[dict[str, Any]]:
    """Effective owner at each booking-relevant email timestamp (engine owner_as_of)."""
    task_created = parse_ts(task["at"])
    rows: list[dict[str, Any]] = []
    for mail in data.mail:
        if not same_org_room(mail, org, room):
            continue
        mail_at = parse_ts(mail["at"])
        if not available(mail_at, as_of):
            continue
        if mail_at < task_created:
            continue
        body = mail.get("body") or ""
        to_addr = (mail.get("to") or "").lower()
        sender = (mail.get("sender") or "").lower()
        relevant = (
            body.startswith("HOLD ")
            or body.startswith("STATUS ")
            or "copperleaf" in to_addr
            or "copperleaf" in sender
        )
        if not relevant:
            continue
        then_owner, then_handoff = owner_as_of(
            data, org=org, room=room, task=task, as_of=mail_at
        )
        rows.append(
            {
                "mailId": mail["id"],
                "at": mail["at"],
                "atIst": to_ist_minute(mail_at),
                "sender": mail.get("sender"),
                "to": mail.get("to"),
                "delivery": mail.get("delivery"),
                "bodyPrefix": body[:48].replace("\n", " "),
                "thenOwnerId": then_owner,
                "thenOwnerName": _staff_name(data, then_owner),
                "thenHandoffId": then_handoff,
            }
        )
    rows.sort(key=lambda r: (parse_ts(r["at"]), r["mailId"]))
    return rows
