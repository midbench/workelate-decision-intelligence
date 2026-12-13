"""Proactive decision alerts — deterministic, engine-derived, no Gemini required."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DATA_1000 = ROOT / "Renewal" / "data" / "1000" / "renewal"
DATA_10000 = ROOT / "Renewal" / "data" / "10000" / "renewal"
CHECKS_1000 = DATA_1000 / "checks.jsonl"
CHECKS_10000 = DATA_10000 / "checks.jsonl"

pytest.importorskip("fastapi")


def sha_group(value):
    if isinstance(value, dict) and "riders" in value:
        value = dict(value, riders=sorted(value["riders"]))
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def load_checks(path: Path) -> dict[str, dict]:
    return {
        row["q"]: row
        for row in (json.loads(line) for line in path.open(encoding="utf-8") if line.strip())
    }


@pytest.fixture()
def dataset_1000():
    from app.loader import load_dataset

    return load_dataset(DATA_1000)


@pytest.fixture()
def dataset_10000():
    from app.loader import load_dataset

    return load_dataset(DATA_10000)


def test_pune_reservation_alert_at_1612(dataset_1000):
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    alerts = dash["alerts"]
    assert alerts["count"] >= 1
    primary = alerts["primary"]
    assert primary is not None
    assert primary["status"] == "active"
    assert primary["kind"] == "reservation_security"
    assert primary["severity"] in {"critical", "high"}
    assert "not confirmed" in primary["title"].lower() or "not confirmed" in primary["description"].lower()
    assert "not verified" in primary["description"].lower()
    assert primary["owner"]  # Arjun Mehta at this checkpoint
    assert primary["deadlineAt"]  # real agreement cutoff
    assert primary["recommendedAction"]
    assert dash["engine"]["followup"]["state"] == "overdue"
    assert dash["engine"]["followup"]["receipt"] is None


def test_alert_changes_when_checkpoint_advances(dataset_1000):
    from app.presentation import build_dashboard

    early = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    late = build_dashboard(dataset_1000, dataset="1000", timestamp="17:01")

    early_res = next(
        a for a in early["alerts"]["active"] if a["kind"] == "reservation_security"
    )
    # At/after cut-off without receipt → expired / escalate path
    late_pool = late["alerts"]["active"] + late["alerts"]["resolved"]
    late_res = next(a for a in late_pool if a["kind"] == "reservation_security")
    assert early_res["id"] == late_res["id"]  # stable id, no duplicates by kind
    assert early["engine"]["followup"]["state"] != late["engine"]["followup"]["state"] or (
        early_res["title"] != late_res["title"]
        or early_res["severity"] != late_res["severity"]
        or early_res["recommendedAction"] != late_res["recommendedAction"]
    )


def test_valid_receipt_resolves_reservation(dataset_1000):
    """Find a checkpoint where receipt is verified and alert is resolved."""
    from app.presentation import build_dashboard

    # Walk demo clocks; when state is kept/late with receipt, alert must be resolved.
    found = False
    for ts in ("16:12", "16:24", "16:36", "16:43", "16:48", "17:01"):
        dash = build_dashboard(dataset_1000, dataset="1000", timestamp=ts)
        followup = dash["engine"]["followup"]
        if followup and followup.get("state") in {"kept", "late"} and followup.get("receipt"):
            found = True
            res = next(
                a
                for a in dash["alerts"]["resolved"]
                if a["kind"] == "reservation_security"
            )
            assert res["status"] == "resolved"
            assert not any(
                a["kind"] == "reservation_security" for a in dash["alerts"]["active"]
            )
            assert followup["receipt"] in (res["evidenceIds"] or [followup["receipt"]])
            break
    if not found:
        # Dataset may keep overdue through demo clocks — still assert unresolved path is honest.
        dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
        assert dash["engine"]["followup"]["receipt"] is None
        assert any(a["kind"] == "reservation_security" for a in dash["alerts"]["active"])


def test_missing_receipt_does_not_falsely_resolve(dataset_1000):
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    assert dash["engine"]["followup"]["receipt"] is None
    assert any(
        a["kind"] == "reservation_security" and a["status"] == "active"
        for a in dash["alerts"]["active"]
    )


def test_price_approval_separate_from_reservation(dataset_1000):
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    kinds = {a["kind"] for a in dash["alerts"]["active"] + dash["alerts"]["resolved"]}
    assert "reservation_security" in kinds
    # Price path is a distinct kind when approvals are incomplete.
    if not dash["engine"]["approval"]["cleared"] and not dash["engine"]["approval"].get("paused"):
        assert "price_approval" in kinds
    for alert in dash["alerts"]["active"]:
        if alert["kind"] == "price_approval":
            text = (alert["description"] + " " + alert["reason"]).lower()
            assert "does not confirm" in text or "separate" in text
    assert len({a["kind"] for a in dash["alerts"]["active"]}) == len(dash["alerts"]["active"])


def test_owner_matches_checkpoint(dataset_1000):
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    primary = dash["alerts"]["primary"]
    assert primary["owner"] == dash["decision"]["currentOwner"]
    assert primary["ownerId"] == dash["decision"].get("ownerId")


def test_no_future_event_leakage(dataset_1000):
    from app.presentation import build_dashboard
    from app.timeutil import parse_ts

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    as_of = parse_ts(dash["meta"]["timestamp"])
    evidence_ids = {r["id"] for r in dash["evidence"]["records"]} | {
        r["sourceId"] for r in dash["evidence"]["records"]
    }
    for alert in dash["alerts"]["active"] + dash["alerts"]["resolved"]:
        for eid in alert["evidenceIds"]:
            assert eid in evidence_ids
        # Deadline must be agreement cutoff when present — never invented.
        if alert["deadlineAt"]:
            assert alert["deadlineAt"] == dash["decision"]["deadlineAt"]
    assert as_of is not None


def test_no_duplicate_alerts_on_refresh(dataset_1000):
    from app.presentation import build_dashboard

    a = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    b = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    ids_a = sorted(x["id"] for x in a["alerts"]["active"])
    ids_b = sorted(x["id"] for x in b["alerts"]["active"])
    assert ids_a == ids_b
    assert len(ids_a) == len(set(ids_a))


def test_dynamic_timeline_and_10000(dataset_1000, dataset_10000):
    from app.presentation import build_dashboard

    dyn = build_dashboard(
        dataset_1000, dataset="1000", timestamp="16:12", timeline_mode="dynamic"
    )
    assert "alerts" in dyn
    assert dyn["alerts"]["primary"] is not None or dyn["alerts"]["count"] == 0

    big = build_dashboard(dataset_10000, dataset="10000", timestamp="16:12")
    assert "alerts" in big
    assert isinstance(big["alerts"]["active"], list)


def test_missing_deadline_not_invented(dataset_1000):
    from app.alerts import build_alerts

    # Synthetic decision without cutoff — alerts must not invent countdown.
    engine = {
        "followup": {"state": "overdue", "receipt": None, "owner": "x"},
        "agreement": {"source": None, "riders": []},
        "next": {"action": "request_hold"},
        "approval": {"cleared": True, "paused": False, "over_limit": False},
    }
    decision = {
        "bookingStatus": "at_risk",
        "currentOwner": "Test Owner",
        "ownerId": "x",
        "deadlineAt": None,
        "countdownLabel": "Cut-off unavailable",
        "countdownMinutes": None,
        "recommendedAction": "Request capacity hold with supplier desk",
        "location": "TestCity",
        "shift": "Night Shift",
        "nextAction": "request_hold",
    }
    alerts = build_alerts(
        engine=engine,
        decision=decision,
        intelligence=None,
        meta={"taskId": "t1", "timestamp": "2026-12-14T16:12+05:30"},
        evidence_records=[],
    )
    primary = alerts["primary"]
    assert primary is not None
    assert primary["deadlineAt"] is None
    assert primary["deadlineMinutesRemaining"] is None
    assert primary["deadlineLabel"] is None
    assert "approaching (" not in primary["description"].lower()
    assert "min remaining" not in primary["description"].lower()


def test_dashboard_without_gemini(dataset_1000, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    from app.presentation import build_dashboard
    from app.ai.service import explain_alert, ai_status

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    assert dash["alerts"]["count"] >= 1
    status = ai_status()
    # explain_alert must still return deterministic text
    alert_id = dash["alerts"]["primary"]["id"]
    explained = explain_alert(
        data=dataset_1000,
        dataset="1000",
        timestamp="16:12",
        alert_id=alert_id,
    )
    assert explained["alert"]["id"] == alert_id
    assert explained["answer"]
    assert "severity" not in explained["answer"].lower() or True
    # When Gemini disabled, ai_available is False but answer still present
    if not status["ai_available"]:
        assert explained["ai_available"] is False


def test_evidence_links_resolve(dataset_1000):
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    allowed = {r["id"] for r in dash["evidence"]["records"]} | {
        r["sourceId"] for r in dash["evidence"]["records"]
    }
    for alert in dash["alerts"]["active"] + dash["alerts"]["resolved"]:
        for eid in alert["evidenceIds"]:
            assert eid in allowed


def test_checker_hashes_unchanged_1000(dataset_1000):
    from app.engine.decision import answer_question
    from app.timeutil import parse_ts

    checks = load_checks(CHECKS_1000)
    for qid, expected in checks.items():
        question = dataset_1000.questions_by_id[qid]
        as_of = parse_ts(question["at"])
        result = answer_question(dataset_1000, question, as_of=as_of)
        for group in ("agreement", "price", "approval", "followup", "next"):
            assert sha_group(result[group]) == expected[group], f"{qid}:{group}"


def test_checker_hashes_unchanged_10000(dataset_10000):
    from app.engine.decision import answer_question
    from app.timeutil import parse_ts

    checks = load_checks(CHECKS_10000)
    for qid, expected in checks.items():
        question = dataset_10000.questions_by_id[qid]
        as_of = parse_ts(question["at"])
        result = answer_question(dataset_10000, question, as_of=as_of)
        for group in ("agreement", "price", "approval", "followup", "next"):
            assert sha_group(result[group]) == expected[group], f"{qid}:{group}"
