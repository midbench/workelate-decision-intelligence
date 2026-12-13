"""Orchestrates the five GUIDE.md result groups for one question."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..loader import Dataset
from ..timeutil import parse_ts
from .access import has_grant
from .agreement import agreement_terms, resolve_agreement
from .approval import resolve_approval
from .followup import resolve_followup
from .next_action import resolve_next
from .price import resolve_price

GROUPS = ("agreement", "price", "approval", "followup", "next")


def _null_result(question_id: str) -> dict[str, Any]:
    return {"q": question_id, **{g: None for g in GROUPS}}


def _public_agreement(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    if raw is None:
        return None
    return {
        "source": raw["source"],
        "riders": list(raw["riders"]),
        "lot": raw["lot"],
        "desk": raw["desk"],
        "cutoff": raw["cutoff"],
        "original": raw["original"],
        "current": raw["current"],
    }


def answer_question(
    data: Dataset,
    question: dict[str, Any],
    *,
    as_of: datetime | None = None,
) -> dict[str, Any]:
    """
    Answer one question. Optional as_of overrides question['at'] for timeline replay
    in the API; CLI uses the question clock only.
    """
    qid = question["id"]
    org = question["org"]
    viewer = question["viewer"]
    task_id = question["task"]
    when = as_of if as_of is not None else parse_ts(question["at"])

    task = data.tasks_by_id.get(task_id)
    if task is None or task.get("org") != org:
        return _null_result(qid)

    room = task["room"]
    if not has_grant(
        data.room_rows("access", org, room),
        org=org,
        room=room,
        viewer=viewer,
        as_of=when,
    ):
        return _null_result(qid)

    agreement_raw = resolve_agreement(
        data,
        org=org,
        room=room,
        source_id=task["source"],
        as_of=when,
    )
    if agreement_raw is None:
        # Authorised but agreement unresolved — still emit structured nulls for groups
        # that cannot be computed. Prefer empty-safe objects only where GUIDE allows.
        return _null_result(qid)

    terms = agreement_terms(agreement_raw)
    price = resolve_price(
        data,
        org=org,
        room=room,
        parent_id=agreement_raw["source"],
        terms=terms,
        current_annual=agreement_raw["current"],
        as_of=when,
    )

    approval = resolve_approval(
        data,
        org=org,
        room=room,
        task_id=task_id,
        quote_id=None if price is None else price["quote"],
        bps=None if price is None else price["bps"],
        year_one=None if price is None else price["year_one"],
        as_of=when,
    )

    followup = resolve_followup(
        data,
        org=org,
        room=room,
        task=task,
        terms=terms,
        as_of=when,
    )

    next_action = resolve_next(
        data,
        org=org,
        room=room,
        task=task,
        cutoff=terms.cutoff,
        followup=followup,
        approval=approval,
        as_of=when,
    )

    return {
        "q": qid,
        "agreement": _public_agreement(agreement_raw),
        "price": price,
        "approval": approval,
        "followup": followup,
        "next": next_action,
    }


def answer_all(data: Dataset) -> list[dict[str, Any]]:
    return [answer_question(data, q) for q in data.questions]
