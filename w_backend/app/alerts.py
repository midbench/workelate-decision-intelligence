"""Proactive decision alerts — presentation-only, derived from engine snapshots.

The deterministic Decision Engine remains the source of truth. This module never
re-implements reservation, approval, ownership or price rules. It only reads the
already-computed engine + presentation fields for the selected checkpoint
(as_of-filtered upstream). Gemini is not required and is never called here.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def build_alerts(
    *,
    engine: dict[str, Any],
    decision: dict[str, Any],
    intelligence: dict[str, Any] | None,
    meta: dict[str, Any],
    evidence_records: list[dict[str, Any]],
    approvals: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build prioritised proactive alerts for the current checkpoint snapshot."""
    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    task_id = meta.get("taskId") or "unknown-task"
    checkpoint = meta.get("timestamp")
    allowed_ids = _evidence_id_set(evidence_records)

    candidates: list[dict[str, Any]] = []
    candidates.extend(
        _reservation_alerts(
            engine=engine,
            decision=decision,
            meta=meta,
            task_id=task_id,
            generated_at=generated_at,
            allowed_ids=allowed_ids,
        )
    )
    candidates.extend(
        _approval_alerts(
            engine=engine,
            decision=decision,
            approvals=approvals,
            task_id=task_id,
            generated_at=generated_at,
            allowed_ids=allowed_ids,
        )
    )
    candidates.extend(
        _pause_alerts(
            engine=engine,
            decision=decision,
            task_id=task_id,
            generated_at=generated_at,
            allowed_ids=allowed_ids,
        )
    )

    # Deduplicate by stable id (one alert per underlying decision kind).
    by_id: dict[str, dict[str, Any]] = {}
    for alert in candidates:
        existing = by_id.get(alert["id"])
        if existing is None or SEVERITY_RANK[alert["severity"]] < SEVERITY_RANK[existing["severity"]]:
            by_id[alert["id"]] = alert

    alerts = list(by_id.values())
    _apply_evidence_change_boost(alerts, intelligence)

    active = [a for a in alerts if a["status"] == "active"]
    resolved = [a for a in alerts if a["status"] == "resolved"]
    active.sort(key=_sort_key)
    resolved.sort(key=_sort_key)

    primary = active[0] if active else None

    return {
        "primary": primary,
        "active": active,
        "resolved": resolved,
        "count": len(active),
        "generatedAt": generated_at,
        "checkpoint": checkpoint,
        "taskId": task_id,
        # Future production hook: external email/task/approval webhooks can
        # invalidate and recompute this payload. Simulated timeline recalculates
        # per checkpoint only — no live integrations are claimed.
        "recalculation": {
            "mode": "checkpoint",
            "triggers": [
                "dataset_change",
                "checkpoint_change",
                "engine_snapshot_change",
            ],
            "liveIntegrationsConnected": False,
        },
    }


def _sort_key(alert: dict[str, Any]) -> tuple:
    minutes = alert.get("deadlineMinutesRemaining")
    # Missing deadline sorts after timed alerts of the same severity.
    time_key = 10_000 if minutes is None else max(minutes, -10_000)
    return (SEVERITY_RANK.get(alert["severity"], 9), time_key, alert["id"])


def _evidence_id_set(records: list[dict[str, Any]]) -> set[str]:
    ids: set[str] = set()
    for row in records:
        for key in ("id", "sourceId"):
            value = row.get(key)
            if isinstance(value, str) and value:
                ids.add(value)
    return ids


def _filter_evidence(ids: list[str | None], allowed: set[str]) -> list[str]:
    out: list[str] = []
    for item in ids:
        if isinstance(item, str) and item in allowed and item not in out:
            out.append(item)
    return out


def _location_phrase(decision: dict[str, Any], meta: dict[str, Any]) -> str:
    location = decision.get("location")
    shift = decision.get("shift")
    if location and shift:
        return f"{location} {shift.lower()} bus reservation"
    subtitle = meta.get("subtitle")
    if subtitle:
        return f"{subtitle} reservation"
    return "Bus reservation"


def _owner_fields(decision: dict[str, Any], followup: dict[str, Any] | None) -> tuple[str | None, str | None]:
    owner_name = decision.get("currentOwner")
    owner_id = decision.get("ownerId")
    if not owner_id and followup:
        owner_id = followup.get("owner")
    if owner_name in (None, "", "—", "Unknown"):
        owner_name = None
    return owner_name, owner_id


def _deadline_fields(decision: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    deadline_at = decision.get("deadlineAt") or meta.get("supplierDeadlineAt")
    minutes = decision.get("countdownMinutes")
    label = decision.get("countdownLabel")
    if not deadline_at:
        return {
            "deadlineAt": None,
            "deadlineLabel": None,
            "deadlineMinutesRemaining": None,
        }
    return {
        "deadlineAt": deadline_at,
        "deadlineLabel": None if label in (None, "Cut-off unavailable") else label,
        "deadlineMinutesRemaining": minutes if isinstance(minutes, int) else None,
    }


def _base_alert(
    *,
    kind: str,
    task_id: str,
    severity: str,
    title: str,
    description: str,
    business_impact: str,
    recommended_action: str,
    reason: str,
    status: str,
    generated_at: str,
    decision: dict[str, Any],
    followup: dict[str, Any] | None,
    meta: dict[str, Any],
    evidence_ids: list[str],
    include_deadline: bool = True,
) -> dict[str, Any]:
    owner_name, owner_id = _owner_fields(decision, followup)
    deadline = (
        _deadline_fields(decision, meta)
        if include_deadline
        else {
            "deadlineAt": None,
            "deadlineLabel": None,
            "deadlineMinutesRemaining": None,
        }
    )
    return {
        "id": f"{task_id}:{kind}",
        "kind": kind,
        "severity": severity,
        "title": title,
        "description": description,
        "businessImpact": business_impact,
        "recommendedAction": recommended_action,
        "owner": owner_name,
        "ownerId": owner_id,
        "evidenceIds": evidence_ids,
        "status": status,
        "lastUpdatedAt": generated_at,
        "reason": reason,
        **deadline,
    }


def _reservation_alerts(
    *,
    engine: dict[str, Any],
    decision: dict[str, Any],
    meta: dict[str, Any],
    task_id: str,
    generated_at: str,
    allowed_ids: set[str],
) -> list[dict[str, Any]]:
    followup = engine.get("followup")
    if followup is None:
        return []

    state = followup.get("state")
    receipt = followup.get("receipt")
    agreement = engine.get("agreement") or {}
    nxt = engine.get("next") or {}
    action = nxt.get("action") or decision.get("nextAction")
    action_label = decision.get("recommendedAction") or "Review reservation status"
    phrase = _location_phrase(decision, meta)
    deadline = _deadline_fields(decision, meta)

    evidence = _filter_evidence(
        [
            receipt,
            agreement.get("source"),
            *(agreement.get("riders") or []),
        ],
        allowed_ids,
    )

    # Qualifying HOLD receipt → reservation security resolved (price stays separate).
    if state in {"kept", "late"} and receipt:
        timing = "on time" if state == "kept" else "after the promised due time"
        return [
            _base_alert(
                kind="reservation_security",
                task_id=task_id,
                severity="low",
                title="Reservation security verified",
                description=(
                    f"A qualifying booking-desk HOLD receipt is verified ({timing}). "
                    f"Receipt id {receipt}."
                ),
                business_impact=(
                    "Capacity hold is evidenced. Price approval remains a separate decision."
                ),
                recommended_action=action_label,
                reason=(
                    f"Engine follow-up state is '{state}' with verified receipt '{receipt}'. "
                    "Reservation alert auto-resolved."
                ),
                status="resolved",
                generated_at=generated_at,
                decision=decision,
                followup=followup,
                meta=meta,
                evidence_ids=evidence,
            )
        ]

    if state not in {"open", "overdue", "expired"}:
        return []

    # Receipt not verified — never claim it is "missing" as absolute fact beyond engine state.
    receipt_clause = (
        "The qualifying booking-desk HOLD receipt is not verified at this checkpoint."
        if not receipt
        else f"Receipt reference '{receipt}' is present but reservation state remains '{state}'."
    )

    if state == "expired":
        severity = "critical"
        title = "Critical: reservation window missed"
        description = (
            f"{phrase.capitalize()} is not confirmed. "
            f"Supplier cut-off has passed. {receipt_clause}"
        )
        impact = (
            "Do not treat buses as secured. Escalation is required before claiming capacity."
        )
    elif state == "overdue":
        minutes = deadline["deadlineMinutesRemaining"]
        # Overdue without a verified HOLD is always serious; critical near/past cut-off.
        if minutes is None:
            severity = "high"
        elif minutes <= 60:
            severity = "critical"
        else:
            severity = "high"
        title = "Critical: reservation not confirmed"
        deadline_clause = ""
        if deadline["deadlineAt"] and deadline["deadlineLabel"]:
            deadline_clause = f" Supplier deadline is approaching ({deadline['deadlineLabel']})."
        elif deadline["deadlineAt"]:
            deadline_clause = " Supplier deadline is approaching."
        # If no deadline in source data, do not invent a countdown.
        description = (
            f"{phrase.capitalize()} is not confirmed.{deadline_clause} {receipt_clause}"
        )
        impact = (
            "Capacity remains unsecured until a qualifying HOLD receipt is verified."
        )
    else:  # open
        minutes = deadline["deadlineMinutesRemaining"]
        if minutes is not None and minutes <= 15:
            severity = "critical"
        elif minutes is not None and minutes <= 30:
            severity = "high"
        else:
            severity = "medium"
        title = "Reservation still unconfirmed"
        deadline_clause = ""
        if deadline["deadlineLabel"]:
            deadline_clause = f" Cut-off status: {deadline['deadlineLabel']}."
        description = (
            f"{phrase.capitalize()} remains open.{deadline_clause} {receipt_clause}"
        )
        impact = "Follow-up is required before the supplier window closes."

    recommended = action_label

    return [
        _base_alert(
            kind="reservation_security",
            task_id=task_id,
            severity=severity,
            title=title,
            description=description,
            business_impact=impact,
            recommended_action=recommended,
            reason=(
                f"Derived from engine follow-up state '{state}', receipt="
                f"{'not verified' if not receipt else receipt}, next.action='{action}'."
            ),
            status="active",
            generated_at=generated_at,
            decision=decision,
            followup=followup,
            meta=meta,
            evidence_ids=evidence,
        )
    ]


def _approval_alerts(
    *,
    engine: dict[str, Any],
    decision: dict[str, Any],
    approvals: dict[str, Any] | None,
    task_id: str,
    generated_at: str,
    allowed_ids: set[str],
) -> list[dict[str, Any]]:
    """Price/approval alerts stay separate from reservation security."""
    approval = engine.get("approval")
    if approval is None:
        return []

    followup = engine.get("followup")
    nxt = engine.get("next") or {}
    action = nxt.get("action") or decision.get("nextAction")
    cleared = bool(approval.get("cleared"))
    paused = bool(approval.get("paused"))
    over_limit = bool(approval.get("over_limit"))

    evidence = _filter_evidence(
        [
            approval.get("finance"),
            approval.get("vp"),
            approval.get("policy"),
        ],
        allowed_ids,
    )

    # When cleared, emit a resolved audit row only if price review is still relevant.
    if cleared and not paused:
        if action in {"review_price", "closed", "request_hold", "escalate"}:
            return [
                _base_alert(
                    kind="price_approval",
                    task_id=task_id,
                    severity="low",
                    title="Price approvals cleared",
                    description=(
                        "Finance and VP sign-offs required for this checkpoint are cleared. "
                        "Reservation security remains a separate decision."
                    ),
                    business_impact="Price path is unblocked; do not conflate with HOLD receipt status.",
                    recommended_action=decision.get("recommendedAction") or "Review approved price figures",
                    reason="Engine approval.cleared is true with pause=false.",
                    status="resolved",
                    generated_at=generated_at,
                    decision=decision,
                    followup=followup,
                    meta={},
                    evidence_ids=evidence,
                    include_deadline=False,
                )
            ]
        return []

    if paused:
        # Covered by pause alert; avoid duplicate active approval noise.
        return []

    if not cleared:
        finance_status = "not verified"
        vp_status = "not verified"
        if approvals and isinstance(approvals.get("items"), list):
            for item in approvals["items"]:
                label = (item.get("label") or "").lower()
                status = item.get("status") or "not verified"
                if "finance" in label:
                    finance_status = status
                if "vp" in label or "vice" in label:
                    vp_status = status

        severity = "high" if over_limit else "medium"
        title = "Price approval incomplete"
        description = (
            f"Price approvals are not cleared at this checkpoint. "
            f"Finance: {finance_status}. VP: {vp_status}. "
            "This does not confirm or deny reservation security."
        )
        return [
            _base_alert(
                kind="price_approval",
                task_id=task_id,
                severity=severity,
                title=title,
                description=description,
                business_impact=(
                    "Commercial figures must not be treated as fully authorised until approvals clear."
                ),
                recommended_action=decision.get("recommendedAction") or "Review price approvals",
                reason=(
                    f"Engine approval.cleared={cleared}, over_limit={over_limit}, "
                    f"paused={paused}. Separate from follow-up reservation state."
                ),
                status="active",
                generated_at=generated_at,
                decision=decision,
                followup=followup,
                meta={},
                evidence_ids=evidence,
                include_deadline=False,
            )
        ]

    return []


def _pause_alerts(
    *,
    engine: dict[str, Any],
    decision: dict[str, Any],
    task_id: str,
    generated_at: str,
    allowed_ids: set[str],
) -> list[dict[str, Any]]:
    approval = engine.get("approval")
    nxt = engine.get("next") or {}
    if approval is None:
        return []
    if not approval.get("paused") and nxt.get("action") != "pause_contact":
        return []

    evidence = _filter_evidence(
        [approval.get("vp"), approval.get("finance"), approval.get("policy")],
        allowed_ids,
    )
    return [
        _base_alert(
            kind="supplier_contact_paused",
            task_id=task_id,
            severity="high",
            title="Supplier contact paused",
            description=(
                "VP pause is active for supplier contact at this checkpoint. "
                "External outreach should wait until the pause is resolved."
            ),
            business_impact="Supplier desk contact is blocked until internal ownership resolves the pause.",
            recommended_action=decision.get("recommendedAction") or "Resolve VP pause internally",
            reason="Engine approval.paused is true and/or next.action is pause_contact.",
            status="active",
            generated_at=generated_at,
            decision=decision,
            followup=engine.get("followup"),
            meta={},
            evidence_ids=evidence,
            include_deadline=False,
        )
    ]


def _apply_evidence_change_boost(
    alerts: list[dict[str, Any]],
    intelligence: dict[str, Any] | None,
) -> None:
    """If new evidence arrived this checkpoint, surface related active alerts."""
    if not intelligence:
        return
    what = intelligence.get("whatChanged") or {}
    new_ids = set(what.get("newEvidenceIds") or [])
    if not new_ids:
        return
    for alert in alerts:
        if alert["status"] != "active":
            continue
        overlap = new_ids.intersection(alert.get("evidenceIds") or [])
        if overlap and alert["severity"] in {"medium", "low"}:
            alert["severity"] = "high"
            alert["reason"] = (
                f"{alert['reason']} New checkpoint evidence touched this alert: "
                f"{', '.join(sorted(overlap))}."
            )
