"""Quote-specific received-mail index for price._qualifying_letter."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.engine.price import _qualifying_letter
from app.loader import Dataset, index_received_mail_by_quote, load_dataset
from app.timeutil import parse_ts

ROOT = Path(__file__).resolve().parents[2]
DATA_1000 = ROOT / "Renewal" / "data" / "1000" / "renewal"


def _mail(
    *,
    mid: str,
    org: str,
    room: str,
    at: str,
    sender: str,
    delivery: str,
    files: list[str],
) -> dict:
    return {
        "id": mid,
        "org": org,
        "room": room,
        "at": at,
        "sender": sender,
        "delivery": delivery,
        "files": files,
        "to": "buyer@example",
        "subject": "quote",
        "body": "",
    }


def _doc(did: str, org: str = "TW", room: str = "roomA") -> dict:
    return {
        "id": did,
        "org": org,
        "room": room,
        "kind": "quotation",
        "status": "issued",
        "at": "2026-12-01T00:00+00:00",
        "effective": "2026-12-01T00:00+00:00",
        "text": "Fleet| INR 1 | year",
    }


def _dataset(mail: list[dict], docs: list[dict]) -> Dataset:
    data = Dataset(folder=Path("."))
    data.mail = mail
    data.documents = docs
    data.docs_by_id = {d["id"]: d for d in docs}
    data.mail_by_org_room_quote = index_received_mail_by_quote(
        mail, docs_by_id=data.docs_by_id
    )
    return data


def test_index_only_received_and_existing_documents():
    docs = [_doc("q1"), _doc("q2")]
    mail = [
        _mail(
            mid="m_recv",
            org="TW",
            room="roomA",
            at="2026-12-14T10:00+00:00",
            sender="supplier@ex",
            delivery="received",
            files=["q1", "missing-doc"],
        ),
        _mail(
            mid="m_draft",
            org="TW",
            room="roomA",
            at="2026-12-14T11:00+00:00",
            sender="supplier@ex",
            delivery="draft",
            files=["q1"],
        ),
        _mail(
            mid="m_bounce",
            org="TW",
            room="roomA",
            at="2026-12-14T12:00+00:00",
            sender="supplier@ex",
            delivery="bounced",
            files=["q2"],
        ),
    ]
    index = index_received_mail_by_quote(mail, docs_by_id={d["id"]: d for d in docs})
    assert [m["id"] for m in index[("TW", "roomA", "q1")]] == ["m_recv"]
    assert ("TW", "roomA", "missing-doc") not in index
    assert ("TW", "roomA", "q2") not in index  # only non-received carried q2


def test_multiple_letters_time_travel_selects_by_as_of():
    docs = [_doc("quoteX")]
    mail = [
        _mail(
            mid="letter_early",
            org="TW",
            room="roomA",
            at="2026-12-14T10:00+00:00",
            sender="desk@supplier.example",
            delivery="received",
            files=["quoteX"],
        ),
        _mail(
            mid="letter_late",
            org="TW",
            room="roomA",
            at="2026-12-14T12:00+00:00",
            sender="desk@supplier.example",
            delivery="received",
            files=["quoteX"],
        ),
    ]
    data = _dataset(mail, docs)
    early = _qualifying_letter(
        data,
        org="TW",
        room="roomA",
        quote_id="quoteX",
        supplier_sender="desk@supplier.example",
        as_of=parse_ts("2026-12-14T10:30+00:00"),
    )
    late = _qualifying_letter(
        data,
        org="TW",
        room="roomA",
        quote_id="quoteX",
        supplier_sender="desk@supplier.example",
        as_of=parse_ts("2026-12-14T12:30+00:00"),
    )
    assert early is not None and early["id"] == "letter_early"
    assert late is not None and late["id"] == "letter_late"


def test_equal_timestamp_tie_break_uses_id():
    docs = [_doc("quoteY")]
    # Same at; higher id wins under max(at, id).
    mail = [
        _mail(
            mid="letter_a",
            org="TW",
            room="roomA",
            at="2026-12-14T11:00+00:00",
            sender="desk@supplier.example",
            delivery="received",
            files=["quoteY"],
        ),
        _mail(
            mid="letter_b",
            org="TW",
            room="roomA",
            at="2026-12-14T11:00+00:00",
            sender="desk@supplier.example",
            delivery="received",
            files=["quoteY"],
        ),
    ]
    data = _dataset(mail, docs)
    chosen = _qualifying_letter(
        data,
        org="TW",
        room="roomA",
        quote_id="quoteY",
        supplier_sender="desk@supplier.example",
        as_of=parse_ts("2026-12-14T11:00+00:00"),
    )
    assert chosen is not None
    assert chosen["id"] == "letter_b"


def test_wrong_sender_excluded():
    docs = [_doc("quoteZ")]
    mail = [
        _mail(
            mid="wrong_sender",
            org="TW",
            room="roomA",
            at="2026-12-14T11:00+00:00",
            sender="other@supplier.example",
            delivery="received",
            files=["quoteZ"],
        ),
        _mail(
            mid="right_sender",
            org="TW",
            room="roomA",
            at="2026-12-14T10:00+00:00",
            sender="desk@supplier.example",
            delivery="received",
            files=["quoteZ"],
        ),
    ]
    data = _dataset(mail, docs)
    chosen = _qualifying_letter(
        data,
        org="TW",
        room="roomA",
        quote_id="quoteZ",
        supplier_sender="desk@supplier.example",
        as_of=parse_ts("2026-12-14T12:00+00:00"),
    )
    assert chosen is not None and chosen["id"] == "right_sender"


def test_non_received_never_selected_even_if_newer():
    docs = [_doc("quoteN")]
    mail = [
        _mail(
            mid="recv_old",
            org="TW",
            room="roomA",
            at="2026-12-14T09:00+00:00",
            sender="desk@supplier.example",
            delivery="received",
            files=["quoteN"],
        ),
        _mail(
            mid="delivered_new",
            org="TW",
            room="roomA",
            at="2026-12-14T15:00+00:00",
            sender="desk@supplier.example",
            delivery="delivered",
            files=["quoteN"],
        ),
    ]
    data = _dataset(mail, docs)
    chosen = _qualifying_letter(
        data,
        org="TW",
        room="roomA",
        quote_id="quoteN",
        supplier_sender="desk@supplier.example",
        as_of=parse_ts("2026-12-14T16:00+00:00"),
    )
    assert chosen is not None and chosen["id"] == "recv_old"
    assert "delivered_new" not in [
        m["id"] for m in data.received_mail_for_quote("TW", "roomA", "quoteN")
    ]


def test_cross_room_and_org_isolation():
    docs = [
        _doc("quoteC", org="TW", room="roomA"),
        _doc("quoteD", org="XX", room="roomA"),
    ]
    mail = [
        _mail(
            mid="tw_a",
            org="TW",
            room="roomA",
            at="2026-12-14T10:00+00:00",
            sender="s@ex",
            delivery="received",
            files=["quoteC"],
        ),
        _mail(
            mid="tw_b",
            org="TW",
            room="roomB",
            at="2026-12-14T11:00+00:00",
            sender="s@ex",
            delivery="received",
            files=["quoteC"],
        ),
        _mail(
            mid="xx_a",
            org="XX",
            room="roomA",
            at="2026-12-14T12:00+00:00",
            sender="s@ex",
            delivery="received",
            files=["quoteD"],
        ),
    ]
    data = _dataset(mail, docs)
    tw_a = _qualifying_letter(
        data,
        org="TW",
        room="roomA",
        quote_id="quoteC",
        supplier_sender="s@ex",
        as_of=parse_ts("2026-12-14T16:00+00:00"),
    )
    tw_b = _qualifying_letter(
        data,
        org="TW",
        room="roomB",
        quote_id="quoteC",
        supplier_sender="s@ex",
        as_of=parse_ts("2026-12-14T16:00+00:00"),
    )
    xx = _qualifying_letter(
        data,
        org="XX",
        room="roomA",
        quote_id="quoteD",
        supplier_sender="s@ex",
        as_of=parse_ts("2026-12-14T16:00+00:00"),
    )
    assert tw_a is not None and tw_a["id"] == "tw_a"
    assert tw_b is not None and tw_b["id"] == "tw_b"
    assert xx is not None and xx["id"] == "xx_a"
    # Wrong org/room must not see the other bucket.
    assert (
        _qualifying_letter(
            data,
            org="TW",
            room="roomA",
            quote_id="quoteD",
            supplier_sender="s@ex",
            as_of=parse_ts("2026-12-14T16:00+00:00"),
        )
        is None
    )


def test_index_rows_are_original_mail_objects():
    docs = [_doc("q1")]
    mail = [
        _mail(
            mid="m1",
            org="TW",
            room="roomA",
            at="2026-12-14T10:00+00:00",
            sender="s@ex",
            delivery="received",
            files=["q1"],
        )
    ]
    data = _dataset(mail, docs)
    bucket = data.received_mail_for_quote("TW", "roomA", "q1")
    assert len(bucket) == 1
    assert bucket[0] is mail[0]


@pytest.mark.parametrize("dataset", ["1000"])
def test_real_dataset_letter_matches_room_scan(dataset):
    """Index path must match brute room-mail filter on the official 1000 corpus."""
    data = load_dataset(DATA_1000)
    # Sample a few (org, room, quote) keys from the index and compare.
    checked = 0
    for (org, room, quote_id), bucket in list(data.mail_by_org_room_quote.items())[:40]:
        senders = {m.get("sender") for m in bucket if m.get("sender")}
        if not senders:
            continue
        sender = next(iter(senders))
        as_of = parse_ts("2026-12-14T17:01+05:30")
        indexed = _qualifying_letter(
            data,
            org=org,
            room=room,
            quote_id=quote_id,
            supplier_sender=sender,
            as_of=as_of,
        )
        # Brute force against room mail (legacy semantics).
        matches = []
        for mail in data.room_rows("mail", org, room):
            if mail.get("delivery") != "received":
                continue
            if mail.get("sender") != sender:
                continue
            if not (parse_ts(mail["at"]) <= as_of):
                continue
            if quote_id not in (mail.get("files") or []):
                continue
            matches.append(mail)
        expected = (
            None
            if not matches
            else max(matches, key=lambda m: (parse_ts(m["at"]), m["id"]))
        )
        assert (indexed is None and expected is None) or (
            indexed is not None
            and expected is not None
            and indexed["id"] == expected["id"]
        )
        checked += 1
    assert checked >= 10
