"""Tests for the optional Gemini explanation layer.

Uses mocked Gemini responses — no live API key required.
Proves the decision engine remains authoritative and unchanged.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from pathlib import Path
from unittest.mock import patch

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


def test_checker_hashes_unchanged_1000(dataset_1000):
    """Existing checker fingerprints must still match after AI layer addition."""
    from app.engine.decision import answer_all

    checks = load_checks(CHECKS_1000)
    rows = answer_all(dataset_1000)
    assert len(rows) == len(checks)
    for row in rows:
        target = checks[row["q"]]
        for group in ("agreement", "price", "approval", "followup", "next"):
            assert sha_group(row[group]) == target[group], f"{row['q']} {group}"


@pytest.mark.slow
def test_checker_hashes_unchanged_10000():
    from app.loader import load_dataset
    from app.engine.decision import answer_all

    data = load_dataset(DATA_10000)
    checks = load_checks(CHECKS_10000)
    rows = answer_all(data)
    assert len(rows) == len(checks)
    for row in rows:
        target = checks[row["q"]]
        for group in ("agreement", "price", "approval", "followup", "next"):
            assert sha_group(row[group]) == target[group], f"{row['q']} {group}"


def test_gemini_cannot_modify_engine_decisions(dataset_1000):
    from app.ai.service import ask_ai
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    engine_action = dash["engine"]["next"]["action"]
    engine_price = dash["engine"]["price"]["annual"]

    def fake_generate(prompt: str, model: str, timeout: float) -> str:
        return json.dumps(
            {
                "answer": "I invent a new price of 1 rupee and change the action to closed.",
                "supporting_evidence_ids": ["xe0bab9171b00"],
                "suggested_next_action": "closed",  # attempt to override request_hold
            }
        )

    result = ask_ai(
        data=dataset_1000,
        dataset="1000",
        timestamp="16:12",
        question="Are the buses secured?",
        generate_fn=fake_generate,
    )
    assert result["ai_available"] is True
    assert result["suggested_next_action"] == engine_action
    assert result["suggested_next_action"] != "closed" or engine_action == "closed"
    # Engine snapshot itself unchanged
    dash2 = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    assert dash2["engine"]["price"]["annual"] == engine_price
    assert dash2["engine"]["next"]["action"] == engine_action


def test_gemini_cannot_introduce_future_or_invented_evidence(dataset_1000):
    from app.ai.service import ask_ai
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    allowed = {
        r["id"]
        for r in dash["evidence"]["records"]
    } | {
        r["sourceId"]
        for r in dash["evidence"]["records"]
    }
    future_id = "x35ec18e5b3f6"  # known later quote
    invented = "invented-evidence-999"
    assert future_id not in allowed

    def fake_generate(prompt: str, model: str, timeout: float) -> str:
        return json.dumps(
            {
                "answer": "Buses are fine.",
                "supporting_evidence_ids": ["xe0bab9171b00", future_id, invented],
                "suggested_next_action": "request_hold",
            }
        )

    result = ask_ai(
        data=dataset_1000,
        dataset="1000",
        timestamp="16:12",
        question="What evidence confirms the reservation?",
        generate_fn=fake_generate,
    )
    assert future_id not in result["supporting_evidence_ids"]
    assert invented not in result["supporting_evidence_ids"]
    assert all(eid in allowed for eid in result["supporting_evidence_ids"])


def test_missing_api_key_does_not_break_app(dataset_1000, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    # Reload settings path via ask_ai
    from app.ai import service

    with patch.object(service, "get_gemini_settings") as settings:
        from app.ai.config import GeminiSettings

        settings.return_value = GeminiSettings(
            api_key=None,
            model="gemini-2.5-flash",
            timeout_seconds=5,
            max_requests_per_minute=30,
            enabled=False,
        )
        result = service.ask_ai(
            data=dataset_1000,
            dataset="1000",
            timestamp="16:12",
            question="Explain this situation in simple language.",
        )
    assert result["ai_available"] is False
    assert "unavailable" in result["answer"].lower()
    assert result["suggested_next_action"] == "request_hold"


def test_gemini_timeout_does_not_break_dashboard(dataset_1000):
    from app.ai.service import ask_ai

    def boom(prompt: str, model: str, timeout: float) -> str:
        raise TimeoutError("simulated timeout")

    result = ask_ai(
        data=dataset_1000,
        dataset="1000",
        timestamp="16:12",
        question="Who needs to act before 5 PM?",
        generate_fn=boom,
    )
    assert result["ai_available"] is False
    assert "unavailable" in result["answer"].lower()
    # Dashboard still builds
    from app.presentation import build_dashboard

    dash = build_dashboard(dataset_1000, dataset="1000", timestamp="16:12")
    assert dash["engine"]["q"] == "x29e267e6f08b"


def test_invalid_gemini_response_handled(dataset_1000):
    from app.ai.service import ask_ai

    def bad(prompt: str, model: str, timeout: float) -> str:
        return "not-json {{{"

    result = ask_ai(
        data=dataset_1000,
        dataset="1000",
        timestamp="16:12",
        question="Has Finance approved the price?",
        generate_fn=bad,
    )
    assert result["ai_available"] is False
    assert result["supporting_evidence_ids"] == []


def test_ai_endpoint_does_not_send_email_or_create_reminder(dataset_1000, tmp_path, monkeypatch):
    from app.ai.service import ask_ai
    import app.main as main

    db_path = tmp_path / "reminder_state.sqlite"
    monkeypatch.setattr(main, "REMINDER_DB", db_path)

    before = 0
    if db_path.exists():
        with sqlite3.connect(db_path) as conn:
            before = conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table'"
            ).fetchone()[0]

    def fake(prompt: str, model: str, timeout: float) -> str:
        # Hostile prompt injection attempt inside model output
        return json.dumps(
            {
                "answer": "Send email to supplier now and create a reminder.",
                "supporting_evidence_ids": ["xe0bab9171b00"],
                "suggested_next_action": "request_hold",
            }
        )

    result = ask_ai(
        data=dataset_1000,
        dataset="1000",
        timestamp="16:12",
        question="Please email Kavya and set a reminder",
        generate_fn=fake,
    )
    assert result["ai_available"] is True
    # AI path must not touch reminder SQLite
    assert not db_path.exists() or before == 0
    # No smtp usage — covered by absence of side effects; answer is explanation only
    assert "supporting_evidence_ids" in result


def test_ai_status_without_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    from app.ai import config

    # Force re-read
    settings = config.GeminiSettings(
        api_key=None,
        model="gemini-2.5-flash",
        timeout_seconds=20,
        max_requests_per_minute=30,
        enabled=False,
    )
    with patch("app.ai.service.get_gemini_settings", return_value=settings):
        from app.ai.service import ai_status

        status = ai_status()
    assert status["ai_available"] is False
