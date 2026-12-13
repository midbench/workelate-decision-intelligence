"""Map engine results into the frontend dashboard payload (no alternate business logic)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .engine.access import same_org_room
from .engine.decision import answer_question
from .loader import Dataset
from .ownership_presentation import (
    build_ownership_snapshot,
    handoff_evidence_entry,
    task_handoffs_as_of,
)
from .timeline import (
    DEMO_PRESETS,
    OPENERS,
    TimelineMode,
    build_checkpoints,
    format_clock_label,
    normalize_timestamp,
)
from .timeutil import available, parse_ts, to_ist_minute

# Back-compat alias for older imports / intelligence helpers.
SIM_TO_CLOCK = DEMO_PRESETS


def resolve_timeline_question(
    data: Dataset,
    *,
    dataset: str,
    timestamp: str,
    task_id: str | None = None,
) -> dict[str, Any]:
    """Pick the lead-viewer question for the selected task at the simulated time."""
    opener_id = OPENERS[dataset]
    opener = data.questions_by_id[opener_id]
    task_id = task_id or opener["task"]
    clock = normalize_timestamp(timestamp)

    task_questions = [q for q in data.questions if q.get("task") == task_id]
    if not task_questions:
        return opener

    # Prefer the opener viewer when present on this task.
    preferred_viewer = opener["viewer"]
    if task_id != opener["task"]:
        preferred_viewer = task_questions[0].get("viewer")

    candidates = [q for q in task_questions if q.get("at") == clock]
    if not candidates:
        as_of = parse_ts(clock)
        prior = [
            q
            for q in task_questions
            if available(parse_ts(q["at"]), as_of)
        ]
        if not prior:
            # No question yet at this clock — use earliest task question as identity shell.
            task_questions.sort(key=lambda q: (parse_ts(q["at"]), q["id"]))
            return task_questions[0]
        prior.sort(key=lambda q: (parse_ts(q["at"]), q["id"]))
        lead_prior = [q for q in prior if q.get("viewer") == preferred_viewer]
        return (lead_prior or prior)[-1]

    lead = [q for q in candidates if q.get("viewer") == preferred_viewer]
    return (lead or candidates)[0]


def build_dashboard(
    data: Dataset,
    *,
    dataset: str,
    timestamp: str,
    timeline_mode: TimelineMode | str = "demo",
    task_id: str | None = None,
) -> dict[str, Any]:
    mode: TimelineMode = "dynamic" if timeline_mode == "dynamic" else "demo"
    clock = normalize_timestamp(timestamp)
    question = resolve_timeline_question(
        data,
        dataset=dataset,
        timestamp=clock,
        task_id=task_id,
    )
    as_of = parse_ts(clock)
    engine = answer_question(data, question, as_of=as_of)

    task = data.tasks_by_id[question["task"]]
    org = question["org"]
    room = task["room"]
    viewer = data.staff_by_id.get(question["viewer"])

    agreement = engine.get("agreement")
    price = engine.get("price")
    approval = engine.get("approval")
    followup = engine.get("followup")
    nxt = engine.get("next")

    cutoff = None if agreement is None else agreement.get("cutoff")
    deadline_label = format_clock_label(cutoff) if cutoff else None

    checkpoints = build_checkpoints(
        data,
        dataset=dataset,
        mode=mode,
        task_id=task["id"],
    )
    ordered_clocks = [c["value"] for c in checkpoints]

    meta = {
        "title": "The 5 PM Decision",
        "subtitle": "Pune Night Shift" if org == "TW" else org,
        "supplierDeadlineLabel": deadline_label,
        "supplierDeadlineAt": cutoff,
        "actor": None if viewer is None else viewer.get("name"),
        "organization": "Tamarind Works" if org == "TW" else org,
        "timestamp": clock,
        "timestampKey": next(
            (k for k, v in DEMO_PRESETS.items() if v == clock),
            None,
        ),
        "timelineMode": mode,
        "dataset": int(dataset),
        "generatedAt": datetime.now().isoformat(),
        "questionId": question["id"],
        "taskId": task["id"],
    }

    decision = _decision_card(data, engine, followup, nxt, agreement, as_of)
    financials = _financials(agreement, price)
    approvals = _approvals(approval, data)
    evidence = _evidence(
        data,
        org=org,
        room=room,
        as_of=as_of,
        task=task,
    )
    ownership = build_ownership_snapshot(
        data,
        org=org,
        room=room,
        task=task,
        followup=followup,
        as_of=as_of,
    )
    responsibility = _responsibility(followup, data, task, ownership=ownership)
    reminder = _reminder(nxt, followup, data)
    drafts = _drafts(agreement, followup, nxt, as_of)

    # Lazy import avoids circular dependency with intelligence → presentation helpers.
    from .intelligence import build_intelligence

    intelligence = build_intelligence(
        data,
        dataset=dataset,
        timestamp=clock,
        engine=engine,
        evidence_records=evidence.get("records") or [],
        question=question,
        task=task,
        viewer_name=None if viewer is None else viewer.get("name"),
        ordered_clocks=ordered_clocks,
        ownership=ownership,
    )

    from .alerts import build_alerts

    alerts = build_alerts(
        engine=engine,
        decision=decision,
        intelligence=intelligence,
        meta=meta,
        evidence_records=evidence.get("records") or [],
        approvals=approvals,
    )

    return {
        "meta": meta,
        "timeline": {
            "mode": mode,
            "checkpoints": checkpoints,
            "selected": clock,
        },
        "decision": decision,
        "financials": financials,
        "approvals": approvals,
        "evidence": evidence,
        "responsibility": responsibility,
        "ownership": ownership,
        "reminder": reminder,
        "drafts": drafts,
        "engine": engine,
        "intelligence": intelligence,
        "alerts": alerts,
    }


def _staff_name(data: Dataset, staff_id: str | None) -> str:
    if not staff_id:
        return "Unknown"
    row = data.staff_by_id.get(staff_id)
    return staff_id if row is None else row.get("name") or staff_id


def _decision_card(
    data: Dataset,
    engine: dict[str, Any],
    followup: dict[str, Any] | None,
    nxt: dict[str, Any] | None,
    agreement: dict[str, Any] | None,
    as_of: datetime,
) -> dict[str, Any]:
    if engine.get("agreement") is None:
        return {
            "bookingStatus": "unknown",
            "currentOwner": "—",
            "ownerRole": "—",
            "deadlineAt": None,
            "countdownLabel": "Cut-off unavailable",
            "countdownMinutes": None,
            "recommendedAction": "No access or unresolved case",
            "recommendedActionDetail": "Viewer lacks a current room grant, or agreement could not be resolved.",
            "urgency": "medium",
            "busesRequired": 12,
            "location": "Pune",
            "shift": "Night Shift",
        }

    state = None if followup is None else followup.get("state")
    booking = {
        "kept": "confirmed",
        "late": "partially_confirmed",
        "open": "unconfirmed",
        "overdue": "at_risk",
        "expired": "missed",
    }.get(state or "", "unknown")

    action = None if nxt is None else nxt.get("action")
    action_labels = {
        "closed": "Reservation closed — review price separately",
        "escalate": "Escalate missed supplier window",
        "pause_contact": "Resolve VP pause internally",
        "review_price": "Review approved price figures",
        "request_hold": "Request capacity hold with supplier desk",
    }
    details = {
        "closed": "A qualifying HOLD receipt exists. Price remains a separate decision.",
        "escalate": "No receipt by cut-off. Do not claim the buses are secured.",
        "pause_contact": "VP paused supplier contact. Ask the owner to resolve internally.",
        "review_price": "Both approvals are valid. Show figures for human review; reservation still open.",
        "request_hold": "Prepare a capacity-only request. Preserve time for a price decision.",
    }

    cutoff = None if agreement is None else agreement.get("cutoff")
    if not cutoff:
        countdown = "Cut-off unavailable"
        minutes: int | None = None
        urgency = "medium"
    else:
        cutoff_dt = parse_ts(cutoff)
        minutes = int((cutoff_dt - as_of).total_seconds() // 60)
        if minutes >= 0:
            countdown = f"{minutes} min remaining"
            urgency = "critical" if minutes <= 15 else "high" if minutes <= 30 else "medium"
        else:
            countdown = f"{abs(minutes)} min past cut-off"
            urgency = "critical"

    owner_id = None if followup is None else followup.get("owner")
    owner_staff = data.staff_by_id.get(owner_id or "")
    return {
        "bookingStatus": booking,
        "currentOwner": _staff_name(data, owner_id),
        "ownerRole": None if owner_staff is None else owner_staff.get("role") or "Task owner",
        "deadlineAt": cutoff,
        "countdownLabel": countdown,
        "countdownMinutes": minutes,
        "recommendedAction": action_labels.get(action or "", "Review case"),
        "recommendedActionDetail": details.get(action or "", ""),
        "urgency": urgency,
        "busesRequired": 12,
        "location": "Pune",
        "shift": "Night Shift",
        "ownerId": owner_id,
        "nextAction": action,
    }


def _financials(
    agreement: dict[str, Any] | None,
    price: dict[str, Any] | None,
) -> dict[str, Any]:
    if agreement is None or price is None:
        return {
            "originalAnnualCost": 0,
            "currentAnnualCost": 0,
            "proposedAnnualCost": 0,
            "percentageIncrease": 0,
            "yearOneTotal": 0,
            "currency": "INR",
            "notes": "Financials unavailable for this snapshot.",
        }
    bps = price["bps"]
    return {
        "originalAnnualCost": agreement["original"],
        "currentAnnualCost": agreement["current"],
        "proposedAnnualCost": price["annual"],
        "percentageIncrease": round(bps / 100, 1),
        "yearOneTotal": price["year_one"],
        "currency": "INR",
        "notes": f"Engine quote {price['quote']} via letter {price['letter']}; increase {price['increase']} INR ({bps} bps).",
    }


def _approvals(approval: dict[str, Any] | None, data: Dataset) -> dict[str, Any]:
    if approval is None:
        return {
            "currentPolicy": "Unavailable",
            "policyReference": "—",
            "items": [],
        }
    policy = data.policy  # find by id
    policy_row = next((p for p in policy if p["id"] == approval.get("policy")), None)
    note = "" if policy_row is None else policy_row.get("note") or ""
    max_bps = None if policy_row is None else policy_row.get("max_bps")
    items = [
        {
            "id": "policy",
            "label": "Current policy",
            "status": "approved" if approval.get("policy") else "pending",
            "actor": "Policy registry",
            "detail": note,
            "updatedAt": None if policy_row is None else policy_row.get("at"),
        },
        {
            "id": "vp",
            "label": "VP approval",
            "status": _signoff_status(data, approval.get("vp"), for_vp=True, over_limit=approval.get("over_limit")),
            "actor": _signoff_actor(data, approval.get("vp")),
            "updatedAt": _signoff_at(data, approval.get("vp")),
            "detail": f"Sign-off {approval.get('vp')}" if approval.get("vp") else "No VP sign-off on exact quote",
        },
        {
            "id": "finance",
            "label": "Finance approval",
            "status": _signoff_status(data, approval.get("finance"), for_vp=False, over_limit=False),
            "actor": _signoff_actor(data, approval.get("finance")),
            "updatedAt": _signoff_at(data, approval.get("finance")),
            "detail": f"Sign-off {approval.get('finance')}" if approval.get("finance") else "No Finance sign-off on exact quote",
        },
        {
            "id": "price",
            "label": "Price approval",
            "status": "approved" if approval.get("cleared") else "pending",
            "detail": "cleared" if approval.get("cleared") else "Not cleared",
        },
    ]
    return {
        "currentPolicy": note or f"max_bps={max_bps}; over_limit={approval.get('over_limit')}; paused={approval.get('paused')}",
        "policyReference": approval.get("policy") or "—",
        "items": items,
        "instruction": approval.get("instruction"),
        "paused": approval.get("paused"),
        "overLimit": approval.get("over_limit"),
        "cleared": approval.get("cleared"),
    }


def _signoff_at(data: Dataset, signoff_id: str | None) -> str | None:
    if not signoff_id:
        return None
    row = next((s for s in data.signoffs if s["id"] == signoff_id), None)
    return None if row is None else row.get("at")


def _signoff_actor(data: Dataset, signoff_id: str | None) -> str | None:
    if not signoff_id:
        return None
    row = next((s for s in data.signoffs if s["id"] == signoff_id), None)
    if row is None:
        return None
    return _staff_name(data, row.get("by"))


def _signoff_status(
    data: Dataset,
    signoff_id: str | None,
    *,
    for_vp: bool,
    over_limit: bool | None,
) -> str:
    if not signoff_id:
        return "pending"
    row = next((s for s in data.signoffs if s["id"] == signoff_id), None)
    if row is None:
        return "pending"
    decision = row.get("decision")
    if for_vp:
        if over_limit:
            return "approved" if decision == "exception" else "rejected"
        return "approved" if decision in ("approved", "exception") else "rejected"
    return "approved" if decision == "cleared" else "rejected"


def _evidence(
    data: Dataset,
    *,
    org: str,
    room: str,
    as_of: datetime,
    task: dict[str, Any] | None = None,
) -> dict[str, Any]:
    records: list[dict[str, Any]] = []

    for doc in data.documents:
        if not same_org_room(doc, org, room) or not available(parse_ts(doc["at"]), as_of):
            continue
        kind = doc.get("kind")
        category = {
            "agreement": "contracts",
            "amendment": "contracts",
            "quotation": "contracts",
        }.get(kind or "", "contracts")
        records.append(
            {
                "id": doc["id"],
                "sourceId": doc["id"],
                "category": category,
                "title": doc.get("title") or doc["id"],
                "timestamp": doc["at"],
                "sender": doc.get("author") or "Document registry",
                "status": {
                    "signed": "verified",
                    "issued": "active",
                    "draft": "pending",
                }.get(doc.get("status") or "", "active"),
                "summary": (doc.get("text") or "")[:160],
            }
        )

    for mail in data.mail:
        if not same_org_room(mail, org, room) or not available(parse_ts(mail["at"]), as_of):
            continue
        records.append(
            {
                "id": mail["id"],
                "sourceId": mail["id"],
                "category": "emails",
                "title": mail.get("subject") or "Email",
                "timestamp": mail["at"],
                "sender": mail.get("sender") or "—",
                "status": {
                    "delivered": "verified",
                    "received": "verified",
                    "bounced": "flagged",
                    "draft": "pending",
                }.get(mail.get("delivery") or "", "active"),
                "summary": (mail.get("body") or "")[:160],
            }
        )

    for chat in data.chat:
        if not same_org_room(chat, org, room) or not available(parse_ts(chat["at"]), as_of):
            continue
        records.append(
            {
                "id": chat["id"],
                "sourceId": chat["id"],
                "category": "chats",
                "title": "Room chat",
                "timestamp": chat["at"],
                "sender": _staff_name(data, chat.get("writer")),
                "status": "active",
                "summary": (chat.get("text") or "")[:160],
            }
        )

    for sig in data.signoffs:
        if not same_org_room(sig, org, room) or not available(parse_ts(sig["at"]), as_of):
            continue
        records.append(
            {
                "id": sig["id"],
                "sourceId": sig["id"],
                "category": "sign_offs",
                "title": f"Sign-off · {sig.get('decision')}",
                "timestamp": sig["at"],
                "sender": _staff_name(data, sig.get("by")),
                "status": "verified",
                "summary": f"Quote {sig.get('quote')}",
            }
        )

    for rem in data.reminders:
        if not same_org_room(rem, org, room) or not available(parse_ts(rem["at"]), as_of):
            continue
        records.append(
            {
                "id": rem["id"],
                "sourceId": rem["id"],
                "category": "delivery_logs",
                "title": f"Reminder · {rem.get('status')}",
                "timestamp": rem["at"],
                "sender": _staff_name(data, rem.get("owner")),
                "status": "active" if rem.get("status") == "open" else "archived",
                "summary": f"Due {rem.get('due')}",
            }
        )

    # Point 04: index active task + handoffs (timestamp-filtered; no future leak).
    if task is not None and available(parse_ts(task["at"]), as_of):
        static_owner = task.get("owner")
        owner_name = _staff_name(data, static_owner)
        records.append(
            {
                "id": task["id"],
                "sourceId": task["id"],
                "category": "handoffs",
                "title": f"Task · {task.get('title') or task['id']}",
                "timestamp": task["at"],
                "sender": owner_name,
                "status": "active",
                "summary": (
                    f"Starting task {task['id']}. Static owner: {owner_name} "
                    f"({static_owner}). Due: {task.get('due')}. "
                    f"{(task.get('summary') or '')[:120]}"
                ),
                "handoffStatus": "task",
                "recipientId": static_owner,
                "recipientName": owner_name,
                "taskId": task["id"],
            }
        )
        for handoff in task_handoffs_as_of(
            data,
            org=org,
            room=room,
            task_id=task["id"],
            as_of=as_of,
        ):
            records.append(
                handoff_evidence_entry(
                    data,
                    handoff,
                    static_owner_id=static_owner,
                )
            )

    records.sort(key=lambda r: r["timestamp"])
    return {
        "categories": [
            "contracts",
            "emails",
            "chats",
            "sign_offs",
            "delivery_logs",
            "handoffs",
        ],
        "records": records,
        "totalCount": len(records),
    }


def _responsibility(
    followup: dict[str, Any] | None,
    data: Dataset,
    task: dict[str, Any],
    ownership: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if followup is None:
        return {
            "taskOwner": "—",
            "ownerRole": "—",
            "handoffStatus": "blocked",
            "dueTime": "—",
            "taskDescription": task.get("summary") or "",
            "blockers": ["Follow-up unavailable"],
        }
    owner = followup.get("owner")
    handoff = followup.get("handoff")
    state = followup.get("state")
    handoff_status = "owned"
    handoff_to = None
    if handoff:
        handoff_status = "handed_off"
        if ownership and ownership.get("effectiveOwnerName"):
            handoff_to = ownership.get("effectiveOwnerName")
        else:
            handoff_to = _staff_name(data, owner)
    if state == "expired":
        handoff_status = "blocked"
    pending = [] if ownership is None else ownership.get("pendingProposals") or []
    return {
        "taskOwner": _staff_name(data, owner),
        "ownerRole": "Task owner",
        "handoffStatus": handoff_status,
        "handoffTo": handoff_to,
        "dueTime": followup.get("due") or to_ist_minute(parse_ts(task["due"])),
        "taskDescription": task.get("summary") or task.get("title") or "",
        "blockers": [] if followup.get("receipt") else [f"Reservation state: {state}"],
        "ownerId": owner,
        "handoffId": handoff,
        "receiptId": followup.get("receipt"),
        "state": state,
        "taskId": task.get("id"),
        "staticOwnerId": None if ownership is None else ownership.get("staticOwnerId"),
        "staticOwnerName": None if ownership is None else ownership.get("staticOwnerName"),
        "ownershipAsOf": None if ownership is None else ownership.get("ownershipAsOf"),
        "pendingProposalIds": [p.get("id") for p in pending if p.get("id")],
        "handoffNullMeans": None if ownership is None else ownership.get("handoffNullMeans"),
    }


def _reminder(
    nxt: dict[str, Any] | None,
    followup: dict[str, Any] | None,
    data: Dataset,
) -> dict[str, Any]:
    if nxt is None:
        return {
            "action": "cancel",
            "statusLabel": "Unavailable",
            "recipient": "—",
            "subject": "—",
            "rationale": "No next-action proposal for this snapshot.",
            "replaySafe": True,
        }
    action = nxt.get("reminder") or "none"
    # Map engine reminder verbs; 'none' surfaces as cancel-equivalent for UI enum.
    ui_action = action if action in ("create", "keep", "replace", "cancel") else "cancel"
    owner = None if followup is None else followup.get("owner")
    owner_staff = data.staff_by_id.get(owner or "")
    return {
        "action": ui_action,
        "statusLabel": f"{action} · ring {nxt.get('ring')}",
        "lastActionAt": None,
        "recipient": None if owner_staff is None else owner_staff.get("email"),
        "subject": "Internal reminder — supplier hold window",
        "rationale": f"Engine reminder={action}; ledger={nxt.get('ledger')}; action={nxt.get('action')}",
        "replaySafe": True,
        "ring": nxt.get("ring"),
        "ledger": nxt.get("ledger"),
        "engineAction": nxt.get("action"),
    }


def _drafts(
    agreement: dict[str, Any] | None,
    followup: dict[str, Any] | None,
    nxt: dict[str, Any] | None,
    as_of: datetime,
) -> dict[str, Any]:
    desk = "supplier-desk@example.invalid"
    lot = "LOT"
    if agreement is not None:
        desk = agreement["desk"]
        lot = agreement["lot"]

    # Capacity-only supplier draft — never include prices, approvals, limits.
    supplier_body = (
        f"DRAFT ONLY — not sent.\n\n"
        f"HOLD {lot} / night shift capacity request\n\n"
        f"Please confirm whether capacity remains available at the desk.\n"
        f"This message does not agree any price or commercial terms.\n"
    )
    internal_body = (
        f"DRAFT ONLY — not sent.\n\n"
        f"Internal reminder regarding the supplier hold window.\n"
        f"Proposed next action: {None if nxt is None else nxt.get('action')}.\n"
        f"Do not share internal prices, approvals or policy limits externally.\n"
    )
    stamp = to_ist_minute(as_of)
    return {
        "supplierEmail": {
            "id": "draft-supplier",
            "kind": "supplier_email",
            "label": "Supplier email draft",
            "to": desk,
            "subject": f"HOLD {lot} / capacity request (draft)",
            "body": supplier_body,
            "isDraft": True,
            "lastUpdatedAt": stamp,
        },
        "internalReminder": {
            "id": "draft-internal",
            "kind": "internal_reminder",
            "label": "Internal reminder draft",
            "to": "procurement-lead@tamarind.example",
            "subject": "Internal reminder — hold window (draft)",
            "body": internal_body,
            "isDraft": True,
            "lastUpdatedAt": stamp,
        },
    }
