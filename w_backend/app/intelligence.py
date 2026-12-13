"""
Presentation-only decision intelligence derived from engine snapshots.

Does not recalculate business outcomes. Diffs and traces are built from
timestamp-filtered `answer_question` results and room evidence already available
at each simulated clock.
"""

from __future__ import annotations

from typing import Any

from .engine.access import resolve_access, same_org_room
from .engine.decision import answer_question
from .loader import Dataset
from .ownership_presentation import HANDOFF_NULL_MEANS, build_ownership_snapshot
from .presentation import resolve_timeline_question
from .timeline import format_clock_label, normalize_timestamp, previous_checkpoint
from .timeutil import available, parse_ts
from datetime import datetime


def _engine_at(
    data: Dataset,
    *,
    dataset: str,
    timestamp: str,
    task_id: str | None = None,
) -> dict[str, Any]:
    clock = normalize_timestamp(timestamp)
    question = resolve_timeline_question(
        data,
        dataset=dataset,
        timestamp=clock,
        task_id=task_id,
    )
    return answer_question(data, question, as_of=parse_ts(clock))


def _evidence_id_set(
    data: Dataset,
    *,
    org: str,
    room: str,
    as_of,
    task_id: str | None = None,
) -> set[str]:
    ids: set[str] = set()
    for collection in (
        data.documents,
        data.mail,
        data.chat,
        data.signoffs,
        data.reminders,
    ):
        for row in collection:
            if not same_org_room(row, org, room):
                continue
            if not available(parse_ts(row["at"]), as_of):
                continue
            ids.add(row["id"])
    if task_id:
        task = data.tasks_by_id.get(task_id)
        if task is not None and available(parse_ts(task["at"]), as_of):
            if same_org_room(task, org, room) or (
                task.get("org") == org and task.get("room") == room
            ):
                ids.add(task_id)
    for row in data.handoffs:
        if not same_org_room(row, org, room):
            continue
        if task_id is not None and row.get("task") != task_id:
            continue
        if not available(parse_ts(row["at"]), as_of):
            continue
        ids.add(row["id"])
    return ids


def _change(label: str, before: Any, after: Any) -> dict[str, Any] | None:
    if before == after:
        return None
    return {"field": label, "from": before, "to": after}


def build_what_changed(
    *,
    current_engine: dict[str, Any],
    previous_engine: dict[str, Any] | None,
    current_evidence_ids: set[str],
    previous_evidence_ids: set[str] | None,
    current_timestamp: str,
    previous_ts: str | None,
) -> dict[str, Any]:
    cur_a = current_engine.get("agreement") or {}
    cur_p = current_engine.get("price") or {}
    cur_ap = current_engine.get("approval") or {}
    cur_f = current_engine.get("followup") or {}
    cur_n = current_engine.get("next") or {}

    changes: list[dict[str, Any]] = []
    if previous_engine is None:
        return {
            "previousTimestamp": None,
            "previousLabel": None,
            "currentTimestamp": current_timestamp,
            "currentLabel": format_clock_label(current_timestamp),
            "isFirstCheckpoint": True,
            "summary": "Opening checkpoint — no prior simulated time to compare.",
            "changes": [],
            "newEvidenceIds": sorted(current_evidence_ids),
            "newEvidenceCount": len(current_evidence_ids),
            "current": {
                "reservationState": cur_f.get("state"),
                "receipt": cur_f.get("receipt"),
                "owner": cur_f.get("owner"),
                "action": cur_n.get("action"),
                "cleared": cur_ap.get("cleared"),
                "quote": cur_p.get("quote"),
            },
        }

    prev_a = previous_engine.get("agreement") or {}
    prev_p = previous_engine.get("price") or {}
    prev_ap = previous_engine.get("approval") or {}
    prev_f = previous_engine.get("followup") or {}
    prev_n = previous_engine.get("next") or {}

    for item in (
        _change("reservationState", prev_f.get("state"), cur_f.get("state")),
        _change("receipt", prev_f.get("receipt"), cur_f.get("receipt")),
        _change("owner", prev_f.get("owner"), cur_f.get("owner")),
        _change("handoff", prev_f.get("handoff"), cur_f.get("handoff")),
        _change("recommendedAction", prev_n.get("action"), cur_n.get("action")),
        _change("reminder", prev_n.get("reminder"), cur_n.get("reminder")),
        _change("overallCleared", prev_ap.get("cleared"), cur_ap.get("cleared")),
        _change("financeSignoff", prev_ap.get("finance"), cur_ap.get("finance")),
        _change("vpSignoff", prev_ap.get("vp"), cur_ap.get("vp")),
        _change("paused", prev_ap.get("paused"), cur_ap.get("paused")),
        _change("quote", prev_p.get("quote"), cur_p.get("quote")),
        _change("annual", prev_p.get("annual"), cur_p.get("annual")),
        _change("yearOne", prev_p.get("year_one"), cur_p.get("year_one")),
        _change("riders", prev_a.get("riders"), cur_a.get("riders")),
    ):
        if item is not None:
            changes.append(item)

    prev_ids = previous_evidence_ids or set()
    new_ids = sorted(current_evidence_ids - prev_ids)

    summary_bits = [f"{c['field']}: {c['from']} → {c['to']}" for c in changes[:4]]
    if new_ids:
        summary_bits.append(f"{len(new_ids)} newly available evidence record(s)")
    summary = (
        "; ".join(summary_bits)
        if summary_bits
        else "No material engine-field changes since the previous checkpoint."
    )

    return {
        "previousTimestamp": previous_ts,
        "previousLabel": None if previous_ts is None else format_clock_label(previous_ts),
        "currentTimestamp": current_timestamp,
        "currentLabel": format_clock_label(current_timestamp),
        "isFirstCheckpoint": False,
        "summary": summary,
        "changes": changes,
        "newEvidenceIds": new_ids,
        "newEvidenceCount": len(new_ids),
        "current": {
            "reservationState": cur_f.get("state"),
            "receipt": cur_f.get("receipt"),
            "owner": cur_f.get("owner"),
            "action": cur_n.get("action"),
            "cleared": cur_ap.get("cleared"),
            "quote": cur_p.get("quote"),
        },
    }


def build_evidence_insights(
    *,
    engine: dict[str, Any],
    evidence_records: list[dict[str, Any]],
    desk: str | None,
    lot: str | None,
) -> list[dict[str, Any]]:
    """Map real evidence records to accept/reject rationales from engine IDs."""
    agreement = engine.get("agreement") or {}
    price = engine.get("price") or {}
    approval = engine.get("approval") or {}
    followup = engine.get("followup") or {}

    source = agreement.get("source")
    riders = set(agreement.get("riders") or [])
    quote = price.get("quote")
    letter = price.get("letter")
    receipt = followup.get("receipt")
    finance = approval.get("finance")
    vp = approval.get("vp")
    instruction = approval.get("instruction")
    policy = approval.get("policy")

    insights: list[dict[str, Any]] = []
    by_id = {r["id"]: r for r in evidence_records}

    def add(
        record_id: str | None,
        *,
        decision: str,
        verdict: str,
        reason: str,
        impact: str,
        kind_hint: str | None = None,
    ) -> None:
        if not record_id or record_id not in by_id:
            return
        row = by_id[record_id]
        insights.append(
            {
                "decision": decision,
                "sourceId": row.get("sourceId") or record_id,
                "recordId": record_id,
                "recordType": kind_hint or row.get("category"),
                "timestamp": row.get("timestamp"),
                "title": row.get("title"),
                "verdict": verdict,  # accepted | rejected | supporting | informational
                "reason": reason,
                "impact": impact,
                "isBookingDeskReceipt": record_id == receipt,
                "isOrdinarySupplierMail": (
                    row.get("category") == "emails"
                    and record_id != receipt
                    and record_id != letter
                ),
            }
        )

    add(
        source,
        decision="Agreement source",
        verdict="accepted",
        reason="Signed source contract from the task; lot/desk/cutoff taken from typed fields in this record.",
        impact="Establishes schedule code, supplier sender and booking desk for all later checks.",
        kind_hint="contracts",
    )
    for rider in sorted(riders):
        add(
            rider,
            decision="Amendment / rider",
            verdict="accepted",
            reason="Latest signed amendment series already in effect at this timestamp (parent = source).",
            impact="Updates current annual charge (Fleet + Standby − Service credit).",
            kind_hint="contracts",
        )
    add(
        quote,
        decision="Price quote",
        verdict="accepted",
        reason="Highest eligible issued quotation on this parent/lot, attached to a qualifying supplier email.",
        impact="Sets annual, increase, bps and year-one totals for approval comparison.",
        kind_hint="contracts",
    )
    add(
        letter,
        decision="Qualifying quote letter",
        verdict="accepted",
        reason="Received supplier email that carries the chosen quote in files.",
        impact="Confirms the quote arrived from the agreement supplier sender.",
        kind_hint="emails",
    )
    add(
        finance,
        decision="Finance sign-off",
        verdict="accepted" if approval.get("cleared") or finance else "supporting",
        reason="Latest Finance vote on the exact quote per room policy.",
        impact="Required for overall price clearance when decision is cleared.",
        kind_hint="sign_offs",
    )
    add(
        vp,
        decision="VP sign-off",
        verdict="accepted" if approval.get("cleared") else "supporting",
        reason="Latest VP vote on the exact quote; over-limit cases require exception.",
        impact="Together with Finance determines overall_cleared.",
        kind_hint="sign_offs",
    )
    add(
        instruction,
        decision="VP chat instruction",
        verdict="supporting",
        reason="Latest VP chat linked to this task (pause/contact guidance).",
        impact="Sets paused when text begins with 'Pause supplier contact'.",
        kind_hint="chats",
    )
    add(
        policy,
        decision="Room policy",
        verdict="accepted",
        reason="Latest room policy at this timestamp.",
        impact="Supplies max_bps, year_one_limit and named Finance/VP officers.",
        kind_hint="contracts",
    )
    if receipt:
        add(
            receipt,
            decision="Booking-desk HOLD receipt",
            verdict="accepted",
            reason=(
                f"Delivered mail to desk {desk or '(agreement desk)'} with body prefix "
                f"'HOLD {lot or '<lot>'} / ' from then-owner or lead before cut-off."
            ),
            impact="Valid temporary reservation receipt — price remains a separate decision.",
            kind_hint="emails",
        )

    handoff_id = followup.get("handoff")
    if handoff_id:
        add(
            handoff_id,
            decision="Accepted task handoff",
            verdict="accepted",
            reason="Latest accepted handoff at or before this checkpoint; transfers effective ownership.",
            impact="Effective owner for reminders and HOLD sender authority follows this handoff.",
            kind_hint="handoffs",
        )
    for row in evidence_records:
        if row.get("category") != "handoffs":
            continue
        rid = row["id"]
        if rid == handoff_id:
            continue
        if any(i["recordId"] == rid for i in insights):
            continue
        status = row.get("handoffStatus") or "proposed"
        if status == "task":
            add(
                rid,
                decision="Starting task ownership",
                verdict="supporting",
                reason="Static task owner record; remains responsible until an accepted handoff.",
                impact="Baseline ownership for Point 04; proposals do not change this alone.",
                kind_hint="handoffs",
            )
            continue
        add(
            rid,
            decision="Proposed task handoff"
            if status == "proposed"
            else "Task handoff record",
            verdict="informational" if status == "proposed" else "supporting",
            reason=(
                "Proposed handoff does not change ownership until accepted."
                if status == "proposed"
                else "Handoff record available at this checkpoint."
            ),
            impact=(
                "Visible ownership trail only — proposals leave the static/effective owner unchanged."
                if status == "proposed"
                else "Supports ownership audit trail."
            ),
            kind_hint="handoffs",
        )

    # Highlight ordinary supplier messages that are NOT the receipt (reject for booking).
    for row in evidence_records:
        if row.get("category") != "emails":
            continue
        rid = row["id"]
        if rid in {receipt, letter}:
            continue
        # Only annotate a few high-signal near-misses already in the explorer
        title = (row.get("title") or "").lower()
        summary = (row.get("summary") or "").lower()
        if "hold" not in summary and "hold" not in title and "confirm" not in title:
            continue
        if any(i["recordId"] == rid for i in insights):
            continue
        insights.append(
            {
                "decision": "Booking reservation",
                "sourceId": row.get("sourceId") or rid,
                "recordId": rid,
                "recordType": "emails",
                "timestamp": row.get("timestamp"),
                "title": row.get("title"),
                "verdict": "rejected",
                "reason": (
                    "Not a qualifying booking-desk HOLD receipt "
                    "(wrong desk, sender, lot prefix, delivery state, or timing)."
                ),
                "impact": "Does not secure the buses; reservation state stays open/overdue/expired until a valid receipt exists.",
                "isBookingDeskReceipt": False,
                "isOrdinarySupplierMail": True,
            }
        )
        if sum(1 for i in insights if i["verdict"] == "rejected") >= 4:
            break

    if not receipt:
        insights.append(
            {
                "decision": "Booking-desk HOLD receipt",
                "sourceId": None,
                "recordId": None,
                "recordType": "emails",
                "timestamp": None,
                "title": "No qualifying receipt at this timestamp",
                "verdict": "rejected",
                "reason": (
                    "No delivered HOLD <exact lot> / message from then-owner or lead "
                    f"to desk {desk or '—'} before cut-off."
                ),
                "impact": "Reservation remains unresolved; next action cannot be closed on receipt.",
                "isBookingDeskReceipt": False,
                "isOrdinarySupplierMail": False,
            }
        )

    return insights


def build_decision_trace(
    *,
    engine: dict[str, Any],
    question: dict[str, Any],
    task: dict[str, Any],
    viewer_name: str | None,
    data: Dataset | None = None,
    evidence_records: list[dict[str, Any]] | None = None,
    as_of: datetime | None = None,
    ownership: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Seven-step engine trace. `result` stays raw; `presentation` is UI-facing."""
    agreement = engine.get("agreement")
    price = engine.get("price")
    approval = engine.get("approval") or {}
    followup = engine.get("followup") or {}
    nxt = engine.get("next") or {}
    evidence_records = evidence_records or []
    evidence_index = {
        row["id"]: row for row in evidence_records if isinstance(row.get("id"), str)
    }
    for row in evidence_records:
        sid = row.get("sourceId")
        if isinstance(sid, str) and sid not in evidence_index:
            evidence_index[sid] = row

    if ownership is None and data is not None and as_of is not None:
        ownership = build_ownership_snapshot(
            data,
            org=question.get("org") or "",
            room=task.get("room") or "",
            task=task,
            followup=followup,
            as_of=as_of,
        )
    ownership = ownership or {}

    access = {
        "granted": False,
        "state": "unavailable",
        "accessId": None,
        "at": None,
    }
    if data is not None and as_of is not None:
        access = resolve_access(
            data.access,
            org=question.get("org") or "",
            room=task.get("room") or "",
            viewer=question.get("viewer") or "",
            as_of=as_of,
        )

    identity_ok = all(
        [
            question.get("org"),
            question.get("viewer"),
            task.get("id"),
            task.get("room"),
        ]
    )
    if identity_ok and access.get("granted"):
        identity_status = "ok"
    elif identity_ok:
        identity_status = "blocked"
    else:
        identity_status = "blocked"

    steps: list[dict[str, Any]] = [
        {
            "step": 1,
            "title": "Identity resolution",
            "status": identity_status,
            "result": {
                "org": question.get("org"),
                "viewer": question.get("viewer"),
                "viewerName": viewer_name,
                "task": task.get("id"),
                "room": task.get("room"),
                # Access is a separate engine check — never inferred from room ID alone.
                "accessGranted": access.get("granted"),
                "accessState": access.get("state"),
                "accessId": access.get("accessId"),
                "accessAt": access.get("at"),
            },
            "explanation": "Trusted question org/viewer/task; room access grant required before any groups are revealed.",
        },
        {
            "step": 2,
            "title": "Agreement and amendment verification",
            "status": "ok" if agreement else "blocked",
            "result": None
            if agreement is None
            else {
                "source": agreement.get("source"),
                "riders": agreement.get("riders"),
                "lot": agreement.get("lot"),
                "desk": agreement.get("desk"),
                "cutoff": agreement.get("cutoff"),
                "original": agreement.get("original"),
                "current": agreement.get("current"),
            },
            "explanation": "Signed source + in-effect signed riders; original = Fleet; current adds Standby and subtracts Service credit.",
        },
        {
            "step": 3,
            "title": "Financial comparison",
            "status": "ok" if price else "blocked",
            "result": None
            if price is None
            else {
                "quote": price.get("quote"),
                "letter": price.get("letter"),
                "annual": price.get("annual"),
                "increase": price.get("increase"),
                "bps": price.get("bps"),
                "year_one": price.get("year_one"),
            },
            "explanation": "Eligible supplier quotation vs current annual; mobilisation once for year-one.",
        },
        {
            "step": 4,
            "title": "Individual approval verification",
            "status": "ok" if approval else "blocked",
            "result": {
                "policy": approval.get("policy"),
                "finance": approval.get("finance"),
                "vp": approval.get("vp"),
                "over_limit": approval.get("over_limit"),
                "cleared": approval.get("cleared"),
                "paused": approval.get("paused"),
                "instruction": approval.get("instruction"),
            },
            "explanation": "Latest policy limits; exact-quote Finance/VP votes; chat cannot approve price.",
        },
        {
            "step": 5,
            "title": "Booking receipt verification",
            "status": "ok" if followup.get("receipt") else "open",
            "result": {
                "state": followup.get("state"),
                "receipt": followup.get("receipt"),
                "due": followup.get("due"),
            },
            "explanation": "Only a delivered HOLD <exact lot> / to the agreement desk from then-owner or lead counts.",
        },
        {
            "step": 6,
            "title": "Task ownership resolution",
            "status": "ok",
            "result": {
                # Engine-authoritative effective owner / accepted handoff at as_of.
                "owner": followup.get("owner"),
                "handoff": followup.get("handoff"),
                # Presentation audit trail (does not alter engine followup).
                "taskId": task.get("id"),
                "staticOwner": task.get("owner"),
                "effectiveOwner": followup.get("owner"),
                "ownershipAsOf": ownership.get("ownershipAsOf"),
                "pendingProposals": [
                    p.get("id") for p in (ownership.get("pendingProposals") or [])
                ],
                "acceptedHandoffs": [
                    a.get("id") for a in (ownership.get("acceptedHandoffs") or [])
                ],
                "handoffNullMeans": ownership.get("handoffNullMeans") or HANDOFF_NULL_MEANS,
            },
            "explanation": (
                "Static task owner until the latest accepted handoff at this timestamp; "
                "proposals do not transfer ownership. handoff=null means no accepted "
                "handoff was effective yet — not that handoff records are absent."
            ),
        },
        {
            "step": 7,
            "title": "Final recommended action",
            "status": "ok" if nxt.get("action") else "blocked",
            "result": {
                "action": nxt.get("action"),
                "reminder": nxt.get("reminder"),
                "ring": nxt.get("ring"),
                "ledger": nxt.get("ledger"),
            },
            "explanation": "Ordered GUIDE table: closed → escalate → pause_contact → review_price → request_hold.",
        },
    ]

    for step in steps:
        step["presentation"] = _trace_presentation(
            step=step,
            engine=engine,
            question=question,
            ownership=ownership,
            task=task,
            data=data,
            evidence_index=evidence_index,
            access=access,
        )
    return steps


_ACTION_LABELS = {
    "closed": "Reservation closed — review price separately",
    "escalate": "Escalate missed supplier window",
    "pause_contact": "Resolve VP pause internally",
    "review_price": "Review approved price figures",
    "request_hold": "Request capacity hold with supplier desk",
}

_FOLLOWUP_STATE_LABELS = {
    "kept": "Kept (HOLD receipt verified by promised due time)",
    "late": "Late (HOLD receipt verified after promised due time)",
    "open": "Open (no qualifying HOLD receipt yet; still within due time)",
    "overdue": "Overdue (no qualifying HOLD receipt; past due, before cut-off)",
    "expired": "Expired (no qualifying HOLD receipt by agreement cut-off)",
}


def _inr(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, (int, float)):
        return None
    # GUIDE: whole INR annual charges from the engine.
    return f"INR {int(value):,}"


def _staff_label(data: Dataset | None, staff_id: str | None) -> str | None:
    if not staff_id:
        return None
    if data is None:
        return staff_id
    row = data.staff_by_id.get(staff_id)
    if row is None:
        return staff_id
    name = row.get("name") or staff_id
    role = row.get("role")
    return f"{name} ({role})" if role else name


def _doc_title(data: Dataset | None, doc_id: str | None) -> str | None:
    if not doc_id or data is None:
        return None
    row = data.docs_by_id.get(doc_id)
    if row is None:
        return None
    return row.get("title") or row.get("kind") or doc_id


def _evidence_ref(
    evidence_index: dict[str, dict[str, Any]],
    record_id: str | None,
    *,
    fallback_title: str | None = None,
    data: Dataset | None = None,
) -> dict[str, Any] | None:
    if not record_id:
        return None
    row = evidence_index.get(record_id)
    title = None if row is None else row.get("title")
    if not title:
        title = _doc_title(data, record_id) or fallback_title or record_id
    return {
        "id": record_id,
        "title": title,
        "category": None if row is None else row.get("category"),
        "inEvidenceExplorer": row is not None,
    }


def _finding(label: str, value: Any, *, verified: bool = True, note: str | None = None) -> dict[str, Any]:
    display = value
    if value is None or value == "" or value == []:
        display = "not verified"
        verified = False
    elif isinstance(value, bool):
        display = "yes" if value else "no"
    elif isinstance(value, list):
        display = ", ".join(str(v) for v in value) if value else "not verified"
        if not value:
            verified = False
    return {
        "label": label,
        "value": display if not isinstance(display, (dict, list)) else str(display),
        "verified": verified,
        "note": note,
    }


def _trace_presentation(
    *,
    step: dict[str, Any],
    engine: dict[str, Any],
    question: dict[str, Any],
    task: dict[str, Any],
    data: Dataset | None,
    evidence_index: dict[str, dict[str, Any]],
    access: dict[str, Any] | None = None,
    ownership: dict[str, Any] | None = None,
) -> dict[str, Any]:
    n = step["step"]
    status = step["status"]
    result = step.get("result") or {}
    explanation = step.get("explanation") or ""
    agreement = engine.get("agreement")
    price = engine.get("price")
    approval = engine.get("approval") or {}
    followup = engine.get("followup") or {}
    nxt = engine.get("next") or {}
    access = access or {}
    ownership = ownership or {}

    findings: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    warnings: list[str] = []
    checked = ""
    why = explanation
    outcome = {
        "ok": "Completed",
        "blocked": "Blocked",
        "open": "Open / unresolved",
    }.get(status, status)

    if n == 1:
        checked = (
            "Resolve trusted question identity and task context, then check the "
            "latest room access grant before protected engine groups are revealed."
        )
        viewer_display = result.get("viewerName") or _staff_label(
            data, question.get("viewer")
        )
        access_state = access.get("state") or result.get("accessState") or "unavailable"
        access_granted = bool(access.get("granted") if "granted" in access else result.get("accessGranted"))
        if access_granted:
            access_label = "Grant verified"
            access_note = (
                f"Latest access row state is 'grant'"
                + (f" (ID {access.get('accessId')})." if access.get("accessId") else ".")
            )
        elif access_state == "unavailable":
            access_label = "Access record unavailable"
            access_note = (
                "No access row for this org/room/viewer at this checkpoint. "
                "Room ID alone does not imply a grant."
            )
        else:
            access_label = f"Access not granted (state: {access_state})"
            access_note = (
                "Latest access row is present but state is not 'grant'. "
                "Protected groups remain hidden."
            )

        findings = [
            _finding("Organisation", result.get("org") or question.get("org")),
            _finding("Viewer", viewer_display),
            _finding("Viewer staff ID", result.get("viewer") or question.get("viewer")),
            _finding("Task reference", result.get("task") or task.get("id")),
            _finding(
                "Workspace / room reference",
                result.get("room") or task.get("room"),
                note="Room identifier only — not an access grant.",
            ),
            _finding(
                "Room access grant",
                access_label,
                verified=access_granted,
                note=access_note,
            ),
        ]
        if access.get("accessId"):
            findings.append(
                _finding(
                    "Access record ID",
                    access.get("accessId"),
                    verified=True,
                    note=None if not access.get("at") else f"Recorded at {access.get('at')}",
                )
            )
            ref = _evidence_ref(
                evidence_index,
                access.get("accessId"),
                fallback_title="Room access grant",
                data=data,
            )
            if ref:
                evidence.append(ref)

        identity_complete = all(
            [
                result.get("org") or question.get("org"),
                result.get("viewer") or question.get("viewer"),
                result.get("task") or task.get("id"),
                result.get("room") or task.get("room"),
            ]
        )
        if identity_complete and access_granted:
            outcome = "Identity resolved · room access granted"
        elif identity_complete:
            outcome = "Identity resolved · room access not granted"
            warnings.append(
                "Identity context is available, but protected information stays hidden until a current grant is verified."
            )
        else:
            outcome = "Identity incomplete"
            warnings.append("One or more identity fields are not verified.")

        if not access_granted:
            warnings.append(
                "Without a current room grant the engine returns null for all five protected groups."
            )
        why = (
            "Identity and context resolution happens before protected information is revealed. "
            "Organisation, viewer, task and room identify the case; a separate access-grant check "
            "authorises reading agreement, price, approval, follow-up and next-action groups."
        )

    elif n == 2:
        checked = (
            "Verify the signed task source agreement and in-effect signed amendments; "
            "extract lot, booking desk, cut-off; compute original (Fleet) and current annual charges."
        )
        if agreement is None:
            findings = [_finding("Agreement", None)]
            warnings.append("Agreement group is null — no signed source available for this checkpoint, or access blocked.")
            outcome = "Blocked — agreement not established"
        else:
            source_id = agreement.get("source")
            riders = agreement.get("riders") or []
            source_title = _doc_title(data, source_id)
            findings = [
                _finding("Selected signed agreement", source_title or source_id, note=f"ID {source_id}" if source_id else None),
                _finding(
                    "Why this agreement",
                    (
                        "Taken from task.source as the signed agreement already available at this checkpoint."
                        if source_id and source_id == task.get("source")
                        else "Resolved by the agreement engine for this org/room/checkpoint."
                    ),
                ),
                _finding(
                    "Applicable signed amendments (riders)",
                    ", ".join((_doc_title(data, rid) or rid) for rid in riders)
                    if riders
                    else None,
                    verified=bool(riders),
                    note=(
                        "Latest recorded signed copy per series already in effect (at and effective ≤ checkpoint)."
                        if riders
                        else "No in-effect signed amendments selected."
                    ),
                ),
                _finding("Lot / schedule code", agreement.get("lot")),
                _finding("Booking desk", agreement.get("desk")),
                _finding("Agreement cut-off", agreement.get("cutoff")),
                _finding(
                    "Original annual charge",
                    _inr(agreement.get("original")),
                    note="GUIDE: Fleet line only, annualised; whole INR.",
                    verified=agreement.get("original") is not None,
                ),
                _finding(
                    "Current annual charge",
                    _inr(agreement.get("current")),
                    note="GUIDE: original + Standby vehicles − Service credit; excludes fit-out and deposit.",
                    verified=agreement.get("current") is not None,
                ),
            ]
            if not riders:
                warnings.append("No signed in-effect amendments were selected for this checkpoint.")
            if not agreement.get("cutoff"):
                warnings.append("Agreement cut-off is not verified in engine output.")
            ref = _evidence_ref(evidence_index, source_id, fallback_title=source_title, data=data)
            if ref:
                evidence.append(ref)
            for rid in riders:
                ref = _evidence_ref(
                    evidence_index,
                    rid,
                    fallback_title=_doc_title(data, rid),
                    data=data,
                )
                if ref:
                    evidence.append(ref)
            why = (
                "These terms define the lot, supplier desk, cut-off and baseline annual charges used by "
                "price, receipt and next-action steps."
            )

    elif n == 3:
        checked = (
            "Select the highest eligible supplier quotation on this parent/lot and compare annual "
            "and year-one totals to the current agreement charge."
        )
        if price is None:
            findings = [_finding("Price group", None)]
            warnings.append("Price group is null — no eligible quotation at this checkpoint, or earlier groups blocked.")
            outcome = "Blocked — price not established"
        else:
            findings = [
                _finding("Quotation document", _doc_title(data, price.get("quote")) or price.get("quote"), note=f"ID {price.get('quote')}" if price.get("quote") else None),
                _finding("Qualifying supplier letter (mail)", price.get("letter")),
                _finding(
                    "Proposed annual",
                    _inr(price.get("annual")),
                    note="GUIDE: Fleet + mandatory Dispatch; whole INR.",
                    verified=price.get("annual") is not None,
                ),
                _finding(
                    "Increase vs current",
                    _inr(price.get("increase")),
                    note="annual − current agreement charge.",
                    verified=price.get("increase") is not None,
                ),
                _finding(
                    "Increase (basis points)",
                    None if price.get("bps") is None else f"{price.get('bps')} bps",
                    note="GUIDE: round(10,000 × increase / current); 100 bps = 1 percentage point.",
                    verified=price.get("bps") is not None,
                ),
                _finding(
                    "Year-one total",
                    _inr(price.get("year_one")),
                    note="GUIDE: annual plus mobilisation once.",
                    verified=price.get("year_one") is not None,
                ),
            ]
            if agreement and agreement.get("current") is not None:
                findings.insert(
                    2,
                    _finding(
                        "Current agreement annual (comparison base)",
                        _inr(agreement.get("current")),
                        verified=True,
                    ),
                )
            for eid, label in (
                (price.get("quote"), "Quotation"),
                (price.get("letter"), "Supplier letter"),
            ):
                ref = _evidence_ref(evidence_index, eid, fallback_title=label, data=data)
                if ref:
                    evidence.append(ref)
            why = (
                "Financial figures come only from the eligible quotation and agreement current charge. "
                "They do not confirm reservation security."
            )

    elif n == 4:
        checked = (
            "Apply the latest policy limit to the exact quote; verify Finance and VP sign-offs; "
            "detect pause instructions. Chat cannot approve price."
        )
        findings = [
            _finding("Policy record", approval.get("policy")),
            _finding("Finance sign-off", approval.get("finance")),
            _finding("VP sign-off", approval.get("vp")),
            _finding("Over policy limit", approval.get("over_limit")),
            _finding("Overall cleared", approval.get("cleared")),
            _finding("Supplier contact paused", approval.get("paused")),
            _finding("Pause / instruction record", approval.get("instruction")),
        ]
        if approval.get("cleared") is False:
            warnings.append("Approvals are not cleared — price is not fully authorised at this checkpoint.")
        if approval.get("finance") is None:
            warnings.append("Finance sign-off on the exact quote is not verified.")
        if approval.get("vp") is None:
            warnings.append("VP sign-off on the exact quote is not verified.")
        if approval.get("paused"):
            warnings.append("VP pause is active — supplier contact should wait.")
        for eid in (
            approval.get("policy"),
            approval.get("finance"),
            approval.get("vp"),
            approval.get("instruction"),
        ):
            ref = _evidence_ref(evidence_index, eid, data=data)
            if ref:
                evidence.append(ref)
        why = (
            "Price approval is separate from HOLD receipt verification. "
            "cleared is true only when required votes satisfy policy for the exact quote."
        )
        if approval.get("cleared"):
            outcome = "Completed — approvals cleared"
        elif approval.get("paused"):
            outcome = "Open — supplier contact paused"
        else:
            outcome = "Open — approvals not cleared"

    elif n == 5:
        checked = (
            "Verify a delivered booking-desk HOLD receipt for the exact lot, sent by then-owner or lead, "
            "strictly before agreement cut-off."
        )
        state = followup.get("state")
        receipt = followup.get("receipt")
        findings = [
            _finding(
                "Reservation state",
                _FOLLOWUP_STATE_LABELS.get(state, state),
                verified=state is not None,
            ),
            _finding("Qualifying HOLD receipt", receipt),
            _finding("Task due time", followup.get("due")),
            _finding("Agreement lot (must match HOLD prefix)", None if agreement is None else agreement.get("lot")),
            _finding("Agreement desk (receipt destination)", None if agreement is None else agreement.get("desk")),
        ]
        if not receipt:
            warnings.append("Qualifying HOLD receipt is not verified at this checkpoint.")
            if state in {"overdue", "expired", "open"}:
                warnings.append("Do not treat buses as secured until a qualifying receipt is verified.")
        ref = _evidence_ref(evidence_index, receipt, fallback_title="HOLD receipt", data=data)
        if ref:
            evidence.append(ref)
        why = (
            "Only a delivered mail starting with HOLD <exact lot> / to the agreement desk from the "
            "then-owner or lead counts. Ordinary supplier mail does not close reservation security."
        )
        outcome = "Verified" if receipt else "Unresolved — receipt not verified"

    elif n == 6:
        checked = (
            "Resolve original task ownership, any pending proposals, and the effective "
            "owner at this checkpoint (static task owner until an accepted handoff)."
        )
        owner_id = followup.get("owner")
        handoff_id = followup.get("handoff")
        static_owner = ownership.get("staticOwnerId") or task.get("owner")
        task_id = ownership.get("taskId") or task.get("id")
        pending = ownership.get("pendingProposals") or []
        pending_ids = [p.get("id") for p in pending if p.get("id")]
        pending_label = (
            ", ".join(pending_ids)
            if pending_ids
            else "None visible at this checkpoint"
        )
        if handoff_id:
            handoff_finding = _finding(
                "Accepted handoff (effective)",
                handoff_id,
                verified=True,
                note="Latest accepted handoff at or before this checkpoint.",
            )
        else:
            handoff_finding = _finding(
                "Accepted handoff (effective)",
                "null — no accepted handoff effective at this checkpoint",
                verified=True,
                note=ownership.get("handoffNullMeans") or HANDOFF_NULL_MEANS,
            )
        findings = [
            _finding(
                "Original task ID",
                task_id,
                note="Starting task record; static owner field lives here.",
            ),
            _finding(
                "Static task owner",
                _staff_label(data, static_owner),
                note=f"Staff ID {static_owner}" if static_owner else None,
            ),
            _finding(
                "Effective owner at checkpoint",
                _staff_label(data, owner_id),
                note=f"Staff ID {owner_id}" if owner_id else None,
            ),
            handoff_finding,
            _finding(
                "Pending proposals",
                pending_label,
                verified=True,
                note="Proposals never transfer ownership; shown separately from accepted handoffs.",
            ),
            _finding(
                "Ownership timestamp",
                ownership.get("ownershipAsOf") or result.get("ownershipAsOf"),
                note="Checkpoint as_of used for historical ownership resolution.",
            ),
        ]
        if not owner_id:
            warnings.append("Owner is not verified in engine follow-up output.")
        if not handoff_id and pending_ids:
            warnings.append(
                "Handoff proposals exist but are not accepted yet — effective owner remains the static task owner."
            )
        # Cite task + handoff source IDs (proposals and accepted when visible).
        for eid, title in (
            (task_id, "Task"),
            (handoff_id, "Accepted handoff"),
            *[(pid, "Proposed handoff") for pid in pending_ids],
        ):
            ref = _evidence_ref(evidence_index, eid, fallback_title=title, data=data)
            if ref:
                evidence.append(ref)
        for row in ownership.get("acceptedHandoffs") or []:
            rid = row.get("id")
            if rid and rid != handoff_id:
                ref = _evidence_ref(
                    evidence_index, rid, fallback_title="Accepted handoff", data=data
                )
                if ref:
                    evidence.append(ref)
        why = (
            "Ownership drives reminder targeting and who may send a qualifying HOLD receipt. "
            "Evaluate owner_as_of at each email timestamp; do not treat handoff=null as "
            "proof that no handoff records exist."
        )
        outcome = "Completed — ownership resolved at checkpoint"

    else:  # step 7
        checked = (
            "Apply the ordered GUIDE decision table using receipt, cut-off expiry, pause and clearance."
        )
        action = nxt.get("action")
        findings = [
            _finding(
                "Recommended action",
                _ACTION_LABELS.get(action, action),
                verified=action is not None,
                note=f"Engine verb: {action}" if action else None,
            ),
            _finding("Reminder proposal", nxt.get("reminder")),
            _finding("Reminder ring time", nxt.get("ring")),
            _finding("Reminder ledger ID", nxt.get("ledger")),
        ]
        if action is None:
            warnings.append("Next-action group did not return an action for this checkpoint.")
        ref = _evidence_ref(evidence_index, nxt.get("ledger"), fallback_title="Reminder ledger", data=data)
        if ref:
            evidence.append(ref)
        why = (
            "Order: closed (receipt) → escalate (past cut-off) → pause_contact → review_price (cleared) → request_hold."
        )
        outcome = _ACTION_LABELS.get(action, action or "not verified")

    # Deduplicate evidence by id
    seen: set[str] = set()
    unique_evidence: list[dict[str, Any]] = []
    for item in evidence:
        eid = item.get("id")
        if not isinstance(eid, str) or eid in seen:
            continue
        seen.add(eid)
        unique_evidence.append(item)

    return {
        "checked": checked,
        "outcome": outcome,
        "findings": findings,
        "whyItMatters": why,
        "evidence": unique_evidence,
        "warnings": warnings,
    }


def build_intelligence(
    data: Dataset,
    *,
    dataset: str,
    timestamp: str,
    engine: dict[str, Any],
    evidence_records: list[dict[str, Any]],
    question: dict[str, Any],
    task: dict[str, Any],
    viewer_name: str | None,
    ordered_clocks: list[str] | None = None,
    ownership: dict[str, Any] | None = None,
) -> dict[str, Any]:
    clock = normalize_timestamp(timestamp)
    as_of = parse_ts(clock)
    org = question["org"]
    room = task["room"]
    current_ids = {r["id"] for r in evidence_records}

    clocks = ordered_clocks or [clock]
    prev_ts = previous_checkpoint(clock, clocks)
    previous_engine = None
    previous_ids: set[str] | None = None
    if prev_ts is not None:
        previous_engine = _engine_at(
            data,
            dataset=dataset,
            timestamp=prev_ts,
            task_id=task["id"],
        )
        previous_ids = _evidence_id_set(
            data,
            org=org,
            room=room,
            as_of=parse_ts(prev_ts),
            task_id=task["id"],
        )

    if ownership is None:
        ownership = build_ownership_snapshot(
            data,
            org=org,
            room=room,
            task=task,
            followup=engine.get("followup"),
            as_of=as_of,
        )

    agreement = engine.get("agreement") or {}
    what_changed = build_what_changed(
        current_engine=engine,
        previous_engine=previous_engine,
        current_evidence_ids=current_ids,
        previous_evidence_ids=previous_ids,
        current_timestamp=clock,
        previous_ts=prev_ts,
    )
    insights = build_evidence_insights(
        engine=engine,
        evidence_records=evidence_records,
        desk=agreement.get("desk"),
        lot=agreement.get("lot"),
    )
    trace = build_decision_trace(
        engine=engine,
        question=question,
        task=task,
        viewer_name=viewer_name,
        data=data,
        evidence_records=evidence_records,
        as_of=as_of,
        ownership=ownership,
    )

    return {
        "timelineLabel": format_clock_label(clock),
        "whatChanged": what_changed,
        "evidenceInsights": insights,
        "decisionTrace": trace,
        "ownership": ownership,
        "checkpointState": {
            "reservationState": (engine.get("followup") or {}).get("state"),
            "owner": (engine.get("followup") or {}).get("owner"),
            "receipt": (engine.get("followup") or {}).get("receipt"),
            "cleared": (engine.get("approval") or {}).get("cleared"),
            "action": (engine.get("next") or {}).get("action"),
            "quote": (engine.get("price") or {}).get("quote"),
            "handoff": (engine.get("followup") or {}).get("handoff"),
            "taskId": task.get("id"),
            "staticOwner": task.get("owner"),
        },
    }
