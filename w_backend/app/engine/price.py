"""Price engine — eligible quotations, annual costs, bps, year-one total."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..loader import Dataset
from ..parse_text import AgreementTerms, annualise, find_line, parse_money_lines
from ..timeutil import available, before_exclusive_end, parse_ts, round_half_away_from_zero
from .access import same_org_room


def resolve_price(
    data: Dataset,
    *,
    org: str,
    room: str,
    parent_id: str,
    terms: AgreementTerms,
    current_annual: int,
    as_of: datetime,
) -> dict[str, Any] | None:
    eligible: list[tuple[dict[str, Any], dict[str, Any]]] = []
    # (quote_doc, qualifying_mail)

    for doc in data.room_rows("documents", org, room):
        if not same_org_room(doc, org, room):
            continue
        if doc.get("kind") != "quotation" or doc.get("status") != "issued":
            continue
        if doc.get("parent") != parent_id:
            continue
        if doc.get("lot") != terms.lot:
            continue
        at = parse_ts(doc["at"])
        effective = parse_ts(doc["effective"])
        if not available(at, as_of) or not available(effective, as_of):
            continue
        access_ends = doc.get("access_ends")
        if access_ends is not None and not before_exclusive_end(as_of, parse_ts(access_ends)):
            # Blocked at access_ends (exclusive end ⇒ invalid when as_of >= access_ends).
            continue

        letter = _qualifying_letter(
            data,
            org=org,
            room=room,
            quote_id=doc["id"],
            supplier_sender=terms.supplier_sender,
            as_of=as_of,
        )
        if letter is None:
            continue
        eligible.append((doc, letter))

    if not eligible:
        return None

    # Highest eligible revision; if tied, most recent qualifying email as letter.
    def sort_key(item: tuple[dict[str, Any], dict[str, Any]]) -> tuple:
        doc, letter = item
        rev = doc.get("revision")
        rev_n = int(rev) if rev is not None else -1
        return (rev_n, parse_ts(letter["at"]), letter["id"], doc["id"])

    quote, letter = max(eligible, key=sort_key)

    lines = parse_money_lines(quote["text"])
    fleet = find_line(lines, "Fleet")
    dispatch = find_line(lines, "Dispatch")
    mobilisation = find_line(lines, "Mobilisation")
    if fleet is None:
        return None

    annual = annualise(fleet.amount, fleet.term)
    if dispatch is not None:
        annual += annualise(dispatch.amount, dispatch.term)
    # Exclude Optional GPS, taxes, Refundable deposit.

    year_one = annual
    if mobilisation is not None:
        year_one += annualise(mobilisation.amount, mobilisation.term)

    increase = int(annual) - int(current_annual)
    if current_annual == 0:
        bps = 0
    else:
        bps = round_half_away_from_zero(10000 * increase / current_annual)

    return {
        "quote": quote["id"],
        "letter": letter["id"],
        "annual": int(annual),
        "increase": int(increase),
        "bps": int(bps),
        "year_one": int(year_one),
    }


def _qualifying_letter(
    data: Dataset,
    *,
    org: str,
    room: str,
    quote_id: str,
    supplier_sender: str,
    as_of: datetime,
) -> dict[str, Any] | None:
    """Issued quote must appear in files on a received email from the supplier sender.

    Candidates come from the structural (org, room, quote_id) received-mail index.
    Sender and as_of filters, plus max(at, id) selection, remain query-time — the
    chosen letter is never cached without as_of.
    """
    matches: list[dict[str, Any]] = []
    for mail in data.received_mail_for_quote(org, room, quote_id):
        if not same_org_room(mail, org, room):
            continue
        # Index is built for delivery == "received" only; keep the check explicit.
        if mail.get("delivery") != "received":
            continue
        if mail.get("sender") != supplier_sender:
            continue
        if not available(parse_ts(mail["at"]), as_of):
            continue
        files = mail.get("files") or []
        if quote_id not in files:
            continue
        matches.append(mail)
    if not matches:
        return None
    return max(matches, key=lambda m: (parse_ts(m["at"]), m["id"]))
