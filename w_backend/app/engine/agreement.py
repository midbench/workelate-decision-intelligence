"""Agreement engine — source contract, riders, original/current annual charges."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..loader import Dataset
from ..parse_text import (
    AgreementTerms,
    amendment_series_key,
    annualise,
    find_line,
    parse_agreement_text,
    parse_money_lines,
)
from ..timeutil import available, parse_ts, to_ist_minute
from .access import same_org_room


def resolve_agreement(
    data: Dataset,
    *,
    org: str,
    room: str,
    source_id: str,
    as_of: datetime,
) -> dict[str, Any] | None:
    source = data.docs_by_id.get(source_id)
    if not source or not same_org_room(source, org, room):
        return None
    if source.get("kind") != "agreement" or source.get("status") != "signed":
        return None
    if not available(parse_ts(source["at"]), as_of):
        return None

    terms = parse_agreement_text(source["text"])
    riders = _select_riders(data, org=org, room=room, parent_id=source_id, as_of=as_of)

    fleet = find_line(terms.lines, "Fleet")
    if fleet is None:
        return None
    original = annualise(fleet.amount, fleet.term)

    standby_annual = 0
    credit_annual = 0
    for rider in riders:
        lines = parse_money_lines(rider["text"])
        standby = find_line(lines, "Standby vehicles")
        if standby is not None:
            standby_annual += annualise(standby.amount, standby.term)
        credit = find_line(lines, "Service credit")
        if credit is not None:
            credit_annual += annualise(credit.amount, credit.term)
        # Exclude One-time fit-out and Refundable deposit (GUIDE.md).

    current = original + standby_annual - credit_annual

    return {
        "source": source_id,
        "riders": [r["id"] for r in riders],
        "lot": terms.lot,
        "desk": terms.desk,
        "cutoff": to_ist_minute(parse_ts(terms.cutoff)),
        "original": int(original),
        "current": int(current),
        "_terms": terms,  # internal — stripped before output
        "_source": source,
    }


def _select_riders(
    data: Dataset,
    *,
    org: str,
    room: str,
    parent_id: str,
    as_of: datetime,
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for doc in data.room_rows("documents", org, room):
        if not same_org_room(doc, org, room):
            continue
        if doc.get("kind") != "amendment":
            continue
        if doc.get("parent") != parent_id:
            continue
        if doc.get("status") != "signed":
            continue
        at = parse_ts(doc["at"])
        effective = parse_ts(doc["effective"])
        # Both at and effective must already apply (start inclusive).
        if not available(at, as_of) or not available(effective, as_of):
            continue
        candidates.append(doc)

    by_series: dict[str, dict[str, Any]] = {}
    for doc in candidates:
        key = amendment_series_key(
            doc.get("title") or "",
            doc.get("text") or "",
            doc.get("docket"),
            doc["id"],
        )
        prev = by_series.get(key)
        if prev is None:
            by_series[key] = doc
            continue
        # Latest recorded signed copy: order by at (after at/effective filter).
        prev_at = parse_ts(prev["at"])
        cur_at = parse_ts(doc["at"])
        if (cur_at, doc["id"]) > (prev_at, prev["id"]):
            by_series[key] = doc

    # Stable output order: by at then id (checker sorts riders for hashing).
    chosen = list(by_series.values())
    chosen.sort(key=lambda d: (parse_ts(d["at"]), d["id"]))
    return chosen


def agreement_terms(agreement: dict[str, Any]) -> AgreementTerms:
    return agreement["_terms"]
