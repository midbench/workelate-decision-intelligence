"""Decision Trace human-readable presentation — no invented facts."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DATA_1000 = ROOT / "Renewal" / "data" / "1000" / "renewal"
DATA_10000 = ROOT / "Renewal" / "data" / "10000" / "renewal"

pytest.importorskip("fastapi")


@pytest.fixture()
def dataset_1000():
    from app.loader import load_dataset

    return load_dataset(DATA_1000)


@pytest.fixture()
def dataset_10000():
    from app.loader import load_dataset

    return load_dataset(DATA_10000)


REQUIRED_PRESENTATION_KEYS = {
    "checked",
    "outcome",
    "findings",
    "whyItMatters",
    "evidence",
    "warnings",
}


def _assert_trace_shape(dash: dict) -> None:
    trace = dash["intelligence"]["decisionTrace"]
    assert len(trace) == 7
    for step in trace:
        assert "result" in step  # raw engine result preserved
        presentation = step["presentation"]
        assert REQUIRED_PRESENTATION_KEYS <= set(presentation)
        assert presentation["checked"]
        assert presentation["outcome"]
        assert presentation["whyItMatters"]
        assert isinstance(presentation["findings"], list)
        assert isinstance(presentation["evidence"], list)
        assert isinstance(presentation["warnings"], list)
        for finding in presentation["findings"]:
            assert "label" in finding and "value" in finding
            assert "verified" in finding
            if not finding["verified"]:
                assert finding["value"] is not None


def test_trace_presentation_1000_multiple_checkpoints(dataset_1000):
    from app.presentation import build_dashboard

    for ts in ("16:12", "16:36", "16:48", "17:01"):
        dash = build_dashboard(dataset_1000, dataset="1000", timestamp=ts)
        _assert_trace_shape(dash)
        # Agreement step must surface lot/desk/cutoff from engine when present
        step2 = dash["intelligence"]["decisionTrace"][1]
        agreement = dash["engine"]["agreement"]
        if agreement:
            labels = {f["label"] for f in step2["presentation"]["findings"]}
            assert "Lot / schedule code" in labels
            assert "Booking desk" in labels
            assert "Agreement cut-off" in labels
            assert "Original annual charge" in labels
            assert "Current annual charge" in labels
            # Raw result unchanged vs engine fields
            assert step2["result"]["source"] == agreement["source"]
            assert step2["result"]["lot"] == agreement["lot"]
            assert step2["result"]["original"] == agreement["original"]


def test_trace_presentation_10000(dataset_10000):
    from app.presentation import build_dashboard

    for ts in ("16:12", "17:01"):
        dash = build_dashboard(dataset_10000, dataset="10000", timestamp=ts)
        _assert_trace_shape(dash)


def test_receipt_step_warns_when_unverified(dataset_1000):
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    step5 = dash["intelligence"]["decisionTrace"][4]
    assert dash["engine"]["followup"]["receipt"] is None
    assert step5["result"]["receipt"] is None
    assert any("not verified" in w.lower() for w in step5["presentation"]["warnings"])
    receipt_finding = next(
        f for f in step5["presentation"]["findings"] if f["label"] == "Qualifying HOLD receipt"
    )
    assert receipt_finding["verified"] is False
    assert receipt_finding["value"] == "not verified"


def test_evidence_ids_are_real(dataset_1000):
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    allowed = {r["id"] for r in dash["evidence"]["records"]} | {
        r["sourceId"] for r in dash["evidence"]["records"]
    }
    engine = dash["engine"]
    engine_ids: set[str] = set()
    if engine.get("agreement"):
        engine_ids.add(engine["agreement"].get("source"))
        engine_ids.update(engine["agreement"].get("riders") or [])
    if engine.get("price"):
        engine_ids.update(
            [engine["price"].get("quote"), engine["price"].get("letter")]
        )
    if engine.get("approval"):
        engine_ids.update(
            [
                engine["approval"].get("policy"),
                engine["approval"].get("finance"),
                engine["approval"].get("vp"),
                engine["approval"].get("instruction"),
            ]
        )
    if engine.get("followup"):
        engine_ids.add(engine["followup"].get("receipt"))
        engine_ids.add(engine["followup"].get("handoff"))
    if engine.get("next"):
        engine_ids.add(engine["next"].get("ledger"))
    # Identity access row is a real access-table ID, not always in evidence explorer.
    step1 = dash["intelligence"]["decisionTrace"][0]["result"] or {}
    engine_ids.add(step1.get("accessId"))
    step6 = dash["intelligence"]["decisionTrace"][5]["result"] or {}
    engine_ids.add(step6.get("taskId"))
    engine_ids.add(step6.get("staticOwner"))
    engine_ids.update(step6.get("pendingProposals") or [])
    engine_ids.update(step6.get("acceptedHandoffs") or [])
    ownership = dash.get("ownership") or {}
    engine_ids.update(ownership.get("sourceIds") or [])
    engine_ids = {i for i in engine_ids if isinstance(i, str) and i}
    for step in dash["intelligence"]["decisionTrace"]:
        for ref in step["presentation"]["evidence"]:
            # Evidence refs must be engine-sourced IDs; explorer membership is optional.
            assert ref["id"]
            assert ref["id"] in allowed or ref["id"] in engine_ids


def test_no_generic_ai_copy_for_agreement_selection(dataset_1000):
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    step2 = dash["intelligence"]["decisionTrace"][1]
    why = next(
        f for f in step2["presentation"]["findings"] if f["label"] == "Why this agreement"
    )
    assert "task.source" in why["value"] or "agreement engine" in why["value"].lower()


def test_identity_step_uses_real_access_grant(dataset_1000):
    from app.presentation import build_dashboard
    from app.engine.access import resolve_access
    from app.timeutil import parse_ts

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    step1 = dash["intelligence"]["decisionTrace"][0]
    result = step1["result"]
    assert result["org"] == "TW"
    assert result["viewerName"] == "Leena Das"
    assert result["task"]
    assert result["room"]
    assert "accessGranted" in result
    assert "accessState" in result

    access = resolve_access(
        dataset_1000.access,
        org=result["org"],
        room=result["room"],
        viewer=result["viewer"],
        as_of=parse_ts(dash["meta"]["timestamp"]),
    )
    assert result["accessGranted"] is access["granted"]
    assert result["accessState"] == access["state"]

    # Room ID alone must not be treated as a grant in presentation copy.
    access_finding = next(
        f for f in step1["presentation"]["findings"] if f["label"] == "Room access grant"
    )
    assert access_finding["verified"] is bool(access["granted"])
    room_finding = next(
        f
        for f in step1["presentation"]["findings"]
        if f["label"] == "Workspace / room reference"
    )
    assert "not an access grant" in (room_finding.get("note") or "").lower()
    assert "agreement group returned" not in access_finding["value"].lower()
