"""Point 04 ownership evidence — presentation only; engine followup unchanged."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DATA_1000 = ROOT / "Renewal" / "data" / "1000" / "renewal"

pytest.importorskip("fastapi")

TASK_ID = "x79d7179279ab"
ARJUN = "x3a55a8c76652"
NISHA = "xac8a486478f2"
PROPOSED = "x052b1c580f99"
ACCEPTED = "x130512d1091d"
RECEIPT = "x1621e74b446a"


@pytest.fixture()
def dataset_1000():
    from app.loader import load_dataset

    return load_dataset(DATA_1000)


def test_ownership_checkpoints_match_engine(dataset_1000):
    from app.presentation import build_dashboard

    expectations = {
        "16:12": (ARJUN, None, {PROPOSED}, set()),
        "2026-12-14T16:20+05:30": (NISHA, ACCEPTED, {PROPOSED}, {ACCEPTED}),
        "16:24": (NISHA, ACCEPTED, {PROPOSED}, {ACCEPTED}),
        "16:48": (NISHA, ACCEPTED, {PROPOSED}, {ACCEPTED}),
    }
    for ts, (owner, handoff, proposed, accepted) in expectations.items():
        dash = build_dashboard(dataset_1000, dataset="1000", timestamp=ts)
        followup = dash["engine"]["followup"]
        ownership = dash["ownership"]
        assert followup["owner"] == owner
        assert followup["handoff"] == handoff
        assert ownership["effectiveOwnerId"] == owner
        assert ownership["handoffId"] == handoff
        assert ownership["staticOwnerId"] == ARJUN
        assert ownership["taskId"] == TASK_ID
        assert {p["id"] for p in ownership["proposedHandoffs"]} == proposed
        assert {a["id"] for a in ownership["acceptedHandoffs"]} == accepted
        # Future handoffs must not leak into earlier clocks.
        ids = {r["id"] for r in dash["evidence"]["records"]}
        assert PROPOSED in ids
        if handoff is None:
            assert ACCEPTED not in ids
        else:
            assert ACCEPTED in ids


def test_handoff_null_semantics_and_step6(dataset_1000):
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    assert dash["engine"]["followup"]["handoff"] is None
    ownership = dash["ownership"]
    assert "not mean" in ownership["handoffNullMeans"].lower() or "does not mean" in ownership[
        "handoffNullMeans"
    ].lower()
    assert ownership["proposedHandoffs"][0]["id"] == PROPOSED

    step6 = dash["intelligence"]["decisionTrace"][5]
    assert step6["result"]["owner"] == ARJUN
    assert step6["result"]["handoff"] is None
    assert step6["result"]["taskId"] == TASK_ID
    assert step6["result"]["staticOwner"] == ARJUN
    assert PROPOSED in step6["result"]["pendingProposals"]

    labels = {f["label"]: f for f in step6["presentation"]["findings"]}
    assert labels["Original task ID"]["value"] == TASK_ID
    assert "Arjun" in labels["Static task owner"]["value"]
    assert "Arjun" in labels["Effective owner at checkpoint"]["value"]
    assert "null" in labels["Accepted handoff (effective)"]["value"].lower()
    assert PROPOSED in labels["Pending proposals"]["value"]

    evidence_ids = {e["id"] for e in step6["presentation"]["evidence"]}
    assert TASK_ID in evidence_ids
    assert PROPOSED in evidence_ids
    assert ACCEPTED not in evidence_ids


def test_accepted_handoff_after_1620(dataset_1000):
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:24")
    step6 = dash["intelligence"]["decisionTrace"][5]
    assert step6["result"]["owner"] == NISHA
    assert step6["result"]["handoff"] == ACCEPTED
    labels = {f["label"]: f for f in step6["presentation"]["findings"]}
    assert "Nisha" in labels["Effective owner at checkpoint"]["value"]
    assert labels["Accepted handoff (effective)"]["value"] == ACCEPTED
    evidence_ids = {e["id"] for e in step6["presentation"]["evidence"]}
    assert ACCEPTED in evidence_ids
    assert TASK_ID in evidence_ids


def test_evidence_explorer_indexes_handoffs(dataset_1000):
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:24")
    assert "handoffs" in dash["evidence"]["categories"]
    by_id = {r["id"]: r for r in dash["evidence"]["records"]}
    assert TASK_ID in by_id
    assert by_id[TASK_ID]["category"] == "handoffs"
    assert PROPOSED in by_id
    assert by_id[PROPOSED]["handoffStatus"] == "proposed"
    assert by_id[PROPOSED]["recipientId"] == NISHA
    assert ACCEPTED in by_id
    assert by_id[ACCEPTED]["handoffStatus"] == "accepted"
    assert by_id[ACCEPTED]["status"] == "verified"


def test_owner_at_emails_uses_mail_timestamp(dataset_1000):
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:48")
    rows = {r["mailId"]: r for r in dash["ownership"]["ownerAtEmails"]}
    # Arjun-era near-miss before handoff
    assert rows["x5b4e22c39057"]["thenOwnerId"] == ARJUN
    assert rows["x5b4e22c39057"]["thenHandoffId"] is None
    # Qualifying receipt after accepted handoff
    assert rows[RECEIPT]["thenOwnerId"] == NISHA
    assert rows[RECEIPT]["thenHandoffId"] == ACCEPTED
    assert dash["engine"]["followup"]["receipt"] == RECEIPT


def test_ai_context_exposes_ownership_ids(dataset_1000):
    from app.ai.context import build_ai_context
    from app.presentation import build_dashboard

    for ts in ("16:12", "16:24"):
        dash = build_dashboard(dataset_1000, dataset="1000", timestamp=ts)
        ctx = build_ai_context(dash)
        assert ctx["ownership"]["taskId"] == TASK_ID
        assert ctx["ownership"]["staticOwnerId"] == ARJUN
        assert ctx["presentation"]["responsibility"]["ownerId"] == dash["engine"][
            "followup"
        ]["owner"]
        assert "handoffId" in ctx["ownership"]
        assert "ownershipAsOf" in ctx["ownership"]
        assert PROPOSED in ctx["allowed_evidence_ids"]
        assert TASK_ID in ctx["allowed_evidence_ids"]
        if ts == "16:12":
            assert ctx["ownership"]["handoffId"] is None
            assert ACCEPTED not in ctx["allowed_evidence_ids"]
            assert any("does not mean" in n.lower() or "not that handoff" in n.lower() for n in ctx["safety_notes"])
        else:
            assert ctx["ownership"]["handoffId"] == ACCEPTED
            assert ACCEPTED in ctx["allowed_evidence_ids"]
            assert ctx["ownership"]["effectiveOwnerId"] == NISHA


def test_source_ids_resolve_to_real_records(dataset_1000):
    from app.presentation import build_dashboard

    known = (
        {r["id"] for r in dataset_1000.handoffs}
        | {r["id"] for r in dataset_1000.mail}
        | {r["id"] for r in dataset_1000.tasks}
        | set(dataset_1000.staff_by_id)
    )
    for ts in ("16:12", "2026-12-14T16:20+05:30", "16:24", "16:48"):
        dash = build_dashboard(dataset_1000, dataset="1000", timestamp=ts)
        for sid in dash["ownership"]["sourceIds"]:
            assert sid in known, f"{sid} missing at {ts}"
        for row in dash["evidence"]["records"]:
            if row["category"] == "handoffs":
                assert row["id"] in known
